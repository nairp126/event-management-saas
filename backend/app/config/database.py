"""
Database configuration for PostgreSQL and Redis connections.

This module sets up SQLAlchemy database engine, session management,
and Redis client for caching and background job queues.
"""

import logging
from typing import Generator, Optional
from contextlib import asynccontextmanager

from sqlalchemy import create_engine, event, text, inspect
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool
import redis.asyncio as redis
import redis as sync_redis
from redis.exceptions import ConnectionError as RedisConnectionError
from fastapi.concurrency import run_in_threadpool

from app.config.settings import get_settings

# Import Base from single source of truth
from app.models.base import Base

# Get settings
settings = get_settings()
logger = logging.getLogger(__name__)

# SQLAlchemy Configuration
DATABASE_URL = settings.get_database_url()

# Create SQLAlchemy engine
if settings.is_testing():
    # Use SQLite in-memory database for testing
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=settings.DEBUG
    )
else:
    # Production PostgreSQL configuration with retry logic
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,  # Validate connections before use
        pool_recycle=300,    # Recycle connections every 5 minutes
        pool_size=20,        # Maximum number of permanent connections
        max_overflow=30,     # Maximum number of overflow connections
        pool_timeout=30,     # Seconds to wait for available connection
        echo=settings.DEBUG, # Log SQL queries in debug mode
        echo_pool=settings.DEBUG,  # Log connection pool events
        future=True,         # Use SQLAlchemy 2.0 API
        # Connection arguments for psycopg3 with retry logic
        connect_args={
            "connect_timeout": 10,       # Connection timeout in seconds
            "keepalives": 1,             # Enable TCP keepalives
            "keepalives_idle": 30,       # Seconds of idle before sending keepalive
            "keepalives_interval": 10,   # Seconds between keepalive retries
            "keepalives_count": 5,       # Number of keepalive retries before fail
        }
    )

# Add connection event listeners
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """Set SQLite pragmas for better performance and integrity."""
    if "sqlite" in str(dbapi_connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA temp_store=MEMORY")
        cursor.execute("PRAGMA mmap_size=268435456")  # 256MB
        cursor.close()

@event.listens_for(engine, "connect")
def set_postgresql_settings(dbapi_connection, connection_record):
    """Set PostgreSQL connection settings for better performance."""
    if "postgresql" in str(dbapi_connection):
        with dbapi_connection.cursor() as cursor:
            # Set timezone
            cursor.execute("SET timezone TO 'UTC'")
            
            # Set search path for multi-tenant schema support
            cursor.execute("SET search_path TO public")
            
            # Optimize for web application workload
            cursor.execute("SET statement_timeout = '30s'")
            cursor.execute("SET lock_timeout = '10s'")

# Create SessionLocal class
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    future=True  # Use SQLAlchemy 2.0 style sessions
)

# Note: Base is imported from app.models.base - single source of truth
# Do not create a new declarative_base() here

# Redis Configuration
REDIS_URL = settings.get_redis_url()

# Create Redis client
redis_client: Optional[redis.Redis] = None

try:
    redis_client = redis.from_url(
        REDIS_URL,
        encoding="utf-8",
        decode_responses=True,
        max_connections=20,
        retry_on_timeout=True,
        retry_on_error=[ConnectionError, RedisConnectionError],
        health_check_interval=30
    )
    logger.info("Redis client initialized successfully")
except Exception as e:
    logger.error(f"Failed to initialize Redis client: {e}")
    redis_client = None

# Create Sync Redis client
sync_redis_client: Optional[sync_redis.Redis] = None

try:
    sync_redis_client = sync_redis.from_url(
        REDIS_URL,
        encoding="utf-8",
        decode_responses=True,
        max_connections=20,
        health_check_interval=30
    )
    logger.info("Sync Redis client initialized successfully")
except Exception as e:
    logger.error(f"Failed to initialize Sync Redis client: {e}")
    sync_redis_client = None


# Database Dependency
def get_db() -> Generator[Session, None, None]:
    """
    Database dependency for FastAPI.
    
    Yields:
        Session: Database session
    """
    db = SessionLocal()
    try:
        yield db
    except Exception as e:
        logger.error(f"Database session error: {e}")
        db.rollback()
        raise
    finally:
        db.close()


@asynccontextmanager
async def get_async_db():
    """
    Async context manager for database sessions.
    
    Yields:
        Session: Database session
    """
    db = SessionLocal()
    try:
        yield db
    except Exception as e:
        logger.error(f"Database session error: {e}")
        db.rollback()
        raise
    finally:
        db.close()


# Redis Dependency
async def get_redis() -> redis.Redis:
    """
    Redis dependency for FastAPI.
    
    Returns:
        redis.Redis: Redis client instance
        
    Raises:
        ConnectionError: If Redis is not available
    """
    if redis_client is None:
        raise ConnectionError("Redis client is not available")
    
    try:
        await redis_client.ping()
        return redis_client
    except Exception as e:
        logger.error(f"Redis connection error: {e}")
        raise ConnectionError("Failed to connect to Redis")


# Database Utilities
class DatabaseManager:
    """Database management utilities."""
    
    @staticmethod
    def create_tables():
        """Create all database tables."""
        try:
            Base.metadata.create_all(bind=engine)
            logger.info("Database tables created successfully")
        except Exception as e:
            logger.error(f"Failed to create database tables: {e}")
            raise
    
    @staticmethod
    def drop_tables():
        """Drop all database tables."""
        try:
            Base.metadata.drop_all(bind=engine)
            logger.info("Database tables dropped successfully")
        except Exception as e:
            logger.error(f"Failed to drop database tables: {e}")
            raise
    
    @staticmethod
    def check_connection() -> bool:
        """
        Check database connection.
        
        Returns:
            bool: True if connection is successful
        """
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info("Database connection check successful")
            return True
        except Exception as e:
            logger.error(f"Database connection check failed: {e}")
            return False
    
    @staticmethod
    def get_table_names() -> list:
        """
        Get list of all table names in the database.
        
        Returns:
            list: List of table names
        """
        try:
            inspector = inspect(engine)
            return inspector.get_table_names()
        except Exception as e:
            logger.error(f"Failed to get table names: {e}")
            return []


# Redis Utilities
class RedisManager:
    """Redis management utilities."""
    
    @staticmethod
    async def check_connection() -> bool:
        """
        Check Redis connection.
        
        Returns:
            bool: True if connection is successful
        """
        if redis_client is None:
            return False
        
        try:
            await redis_client.ping()
            logger.info("Redis connection check successful")
            return True
        except Exception as e:
            logger.error(f"Redis connection check failed: {e}")
            return False
    
    @staticmethod
    async def get_info() -> dict:
        """
        Get Redis server information.
        
        Returns:
            dict: Redis server info
        """
        if redis_client is None:
            return {}
        
        try:
            return await redis_client.info()
        except Exception as e:
            logger.error(f"Failed to get Redis info: {e}")
            return {}
    
    @staticmethod
    async def flush_all() -> bool:
        """
        Flush all Redis data (use with caution).
        
        Returns:
            bool: True if successful
        """
        if redis_client is None:
            return False
        
        try:
            await redis_client.flushall()
            logger.warning("Redis flushall executed - all data cleared")
            return True
        except Exception as e:
            logger.error(f"Failed to flush Redis: {e}")
            return False
    
    @staticmethod
    async def get_memory_usage() -> dict:
        """
        Get Redis memory usage information.
        
        Returns:
            dict: Memory usage information
        """
        if redis_client is None:
            return {}
        
        try:
            info = await redis_client.info("memory")
            return {
                "used_memory": info.get("used_memory", 0),
                "used_memory_human": info.get("used_memory_human", "0B"),
                "used_memory_peak": info.get("used_memory_peak", 0),
                "used_memory_peak_human": info.get("used_memory_peak_human", "0B"),
                "maxmemory": info.get("maxmemory", 0),
                "maxmemory_human": info.get("maxmemory_human", "0B"),
            }
        except Exception as e:
            logger.error(f"Failed to get Redis memory info: {e}")
            return {}


# Transaction Management
class TransactionManager:
    """Database transaction management utilities."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def __enter__(self):
        return self.db
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            self.db.rollback()
            logger.error(f"Transaction rolled back due to {exc_type.__name__}: {exc_val}")
        else:
            try:
                self.db.commit()
            except Exception as e:
                self.db.rollback()
                logger.error(f"Transaction commit failed: {e}")
                raise


# Cache Management
class CacheManager:
    """Redis cache management utilities."""
    
    def __init__(self):
        self.redis = redis_client
    
    async def get(self, key: str) -> Optional[str]:
        """
        Get value from cache.
        
        Args:
            key: Cache key
            
        Returns:
            Optional[str]: Cached value or None
        """
        if self.redis is None:
            return None
        
        try:
            return await self.redis.get(key)
        except Exception as e:
            logger.error(f"Cache get error for key {key}: {e}")
            return None
    
    async def set(self, key: str, value: str, expire: int = 3600) -> bool:
        """
        Set value in cache.
        
        Args:
            key: Cache key
            value: Value to cache
            expire: Expiration time in seconds
            
        Returns:
            bool: True if successful
        """
        if self.redis is None:
            return False
        
        try:
            await self.redis.set(key, value, ex=expire)
            return True
        except Exception as e:
            logger.error(f"Cache set error for key {key}: {e}")
            return False
    
    async def delete(self, key: str) -> bool:
        """
        Delete key from cache.
        
        Args:
            key: Cache key to delete
            
        Returns:
            bool: True if successful
        """
        if self.redis is None:
            return False
        
        try:
            await self.redis.delete(key)
            return True
        except Exception as e:
            logger.error(f"Cache delete error for key {key}: {e}")
            return False
    
    async def exists(self, key: str) -> bool:
        """
        Check if key exists in cache.
        
        Args:
            key: Cache key to check
            
        Returns:
            bool: True if key exists
        """
        if self.redis is None:
            return False
        
        try:
            return await self.redis.exists(key) > 0
        except Exception as e:
            logger.error(f"Cache exists error for key {key}: {e}")
            return False
    
    async def increment(self, key: str, amount: int = 1) -> Optional[int]:
        """
        Increment counter in cache.
        
        Args:
            key: Cache key
            amount: Amount to increment by
            
        Returns:
            Optional[int]: New value or None
        """
        if self.redis is None:
            return None
        
        try:
            return await self.redis.incr(key, amount)
        except Exception as e:
            logger.error(f"Cache increment error for key {key}: {e}")
            return None
    
    async def set_with_lock(self, key: str, value: str, expire: int = 3600, lock_timeout: int = 10) -> bool:
        """
        Set value with distributed lock.
        
        Args:
            key: Cache key
            value: Value to set
            expire: Expiration time in seconds
            lock_timeout: Lock timeout in seconds
            
        Returns:
            bool: True if successful
        """
        if self.redis is None:
            return False
        
        lock_key = f"lock:{key}"
        
        try:
            # Try to acquire lock
            if await self.redis.set(lock_key, "1", ex=lock_timeout, nx=True):
                try:
                    # Set the value
                    await self.redis.set(key, value, ex=expire)
                    return True
                finally:
                    # Release lock
                    await self.redis.delete(lock_key)
            else:
                logger.warning(f"Failed to acquire lock for key {key}")
                return False
            return False
        except Exception as e:
            logger.error(f"Cache set with lock error for key {key}: {e}")
            return False


class SyncCacheManager:
    """Synchronous Redis cache management utilities."""

    def __init__(self):
        self.redis = sync_redis_client

    def get(self, key: str) -> Optional[str]:
        """Get value from cache."""
        if self.redis is None:
            return None
        try:
            return self.redis.get(key)
        except Exception as e:
            logger.error(f"Sync Cache get error for key {key}: {e}")
            return None

    def set(self, key: str, value: str, expire: int = 3600) -> bool:
        """Set value in cache."""
        if self.redis is None:
            return False
        try:
            self.redis.set(key, value, ex=expire)
            return True
        except Exception as e:
            logger.error(f"Sync Cache set error for key {key}: {e}")
            return False

    def delete(self, key: str) -> bool:
        """Delete key from cache."""
        if self.redis is None:
            return False
        try:
            self.redis.delete(key)
            return True
        except Exception as e:
            logger.error(f"Sync Cache delete error for key {key}: {e}")
            return False

    def exists(self, key: str) -> bool:
        """Check if key exists in cache."""
        if self.redis is None:
            return False
        try:
            return self.redis.exists(key) > 0
        except Exception as e:
            logger.error(f"Sync Cache exists error for key {key}: {e}")
            return False

    def increment(self, key: str, amount: int = 1) -> Optional[int]:
        """Increment counter in cache."""
        if self.redis is None:
            return None
        try:
            return self.redis.incr(key, amount)
        except Exception as e:
            logger.error(f"Sync Cache increment error for key {key}: {e}")
            return None

    def set_with_lock(self, key: str, value: str, expire: int = 3600, lock_timeout: int = 10) -> bool:
        """Set value with distributed lock."""
        if self.redis is None:
            return False
        
        lock_key = f"lock:{key}"
        try:
            if self.redis.set(lock_key, "1", ex=lock_timeout, nx=True):
                try:
                    self.redis.set(key, value, ex=expire)
                    return True
                finally:
                    self.redis.delete(lock_key)
            else:
                logger.warning(f"Failed to acquire lock for key {key}")
                return False
        except Exception as e:
            logger.error(f"Sync Cache set with lock error for key {key}: {e}")
            return False


# Global cache manager instances
cache_manager = CacheManager()
sync_cache_manager = SyncCacheManager()

# Health Check Functions
async def check_database_health() -> dict:
    """
    Check database health.
    
    Returns:
        dict: Health status information
    """
    try:
        db_manager = DatabaseManager()
        # Run blocking connection check in thread pool
        is_connected = await run_in_threadpool(db_manager.check_connection)
        
        return {
            "status": "healthy" if is_connected else "unhealthy",
            "connection": is_connected,
            "url": DATABASE_URL.split("@")[-1] if "@" in DATABASE_URL else "masked"
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "connection": False,
            "error": str(e)
        }


async def check_redis_health() -> dict:
    """
    Check Redis health.
    
    Returns:
        dict: Health status information
    """
    try:
        redis_manager = RedisManager()
        is_connected = await redis_manager.check_connection()
        
        health_info = {
            "status": "healthy" if is_connected else "unhealthy",
            "connection": is_connected
        }
        
        if is_connected:
            memory_info = await redis_manager.get_memory_usage()
            health_info["memory"] = memory_info
        
        return health_info
    except Exception as e:
        return {
            "status": "unhealthy", 
            "connection": False,
            "error": str(e)
        }


# CLI utilities
if __name__ == "__main__":
    import asyncio
    import sys
    
    async def main():
        if len(sys.argv) > 1:
            command = sys.argv[1]
            
            if command == "check-db":
                health = await check_database_health()
                print(f"Database Health: {health}")
            
            elif command == "check-redis":
                health = await check_redis_health()
                print(f"Redis Health: {health}")
            
            elif command == "create-tables":
                DatabaseManager.create_tables()
                print("Database tables created")
            
            elif command == "drop-tables":
                confirm = input("Are you sure you want to drop all tables? (yes/no): ")
                if confirm.lower() == "yes":
                    DatabaseManager.drop_tables()
                    print("Database tables dropped")
                else:
                    print("Operation cancelled")
            
            else:
                print("Usage: python database.py [check-db|check-redis|create-tables|drop-tables]")
        else:
            # Run health checks
            print("Database Health:", await check_database_health())
            print("Redis Health:", await check_redis_health())
    
    asyncio.run(main())