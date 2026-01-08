"""
Consolidated database configuration for PostgreSQL, SQLite, and Redis connections.

This module provides comprehensive database and cache management including:
- SQLAlchemy database engine and session management
- Redis client for caching and background job queues
- Transaction management utilities
- Database maintenance and monitoring tools
- Health checking and performance monitoring
- Bulk operations support
"""

import logging
import time
from contextlib import contextmanager, asynccontextmanager
from typing import Generator, Optional, List, Dict, Any

from sqlalchemy import create_engine, event, pool
from sqlalchemy.engine import Engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool, QueuePool
import redis.asyncio as redis
from redis.exceptions import ConnectionError as RedisConnectionError

from app.models.base import Base as ModelBase
from app.models.user import User, OrganizationUser
from app.models.organization import Organization  
from app.models.event import Event
from app.models.attendee import Attendee
from app.models.attendance import AttendanceRecord
from app.models.ticket import Ticket, TicketScanLog, TicketTemplate

from app.config.settings import get_settings  # Get settings
settings = get_settings()
logger = logging.getLogger(__name__)

# =============================================================================
# DATABASE CONFIGURATION
# =============================================================================

# Database connection string
DATABASE_URL = settings.get_database_url()

def create_database_engine() -> Engine:
    """Create and configure database engine based on environment."""
    
    if settings.is_testing():
        # SQLite in-memory configuration for testing
        # Using StaticPool to maintain the same connection throughout the test session
        engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            echo=settings.DEBUG,
            future=True
        )
    else:
        # PostgreSQL configuration for production
        engine = create_engine(
            DATABASE_URL,
            poolclass=QueuePool,
            pool_size=20,               # Number of connections to maintain
            max_overflow=30,            # Additional connections beyond pool_size
            pool_pre_ping=True,         # Validate connections before use
            pool_recycle=300,           # Recycle connections every 5 minutes
            echo=settings.DEBUG,        # Log SQL queries in debug mode
            echo_pool=settings.DEBUG,   # Log connection pool events
            future=True                 # Use SQLAlchemy 2.0 API
        )
    
    return engine

# Create database engine
engine = create_database_engine()

# Create SessionLocal class
SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,  # Keep objects accessible after commit
    future=True              # Use SQLAlchemy 2.0 style sessions
)

# Create declarative base
#Base = declarative_base()

# =============================================================================
# DATABASE EVENT LISTENERS
# =============================================================================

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

@event.listens_for(engine, "before_cursor_execute")
def receive_before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    """Log SQL statements and track execution time in debug mode."""
    if settings.DEBUG and logger.isEnabledFor(logging.DEBUG):
        logger.debug(f"SQL: {statement}")
        if parameters:
            logger.debug(f"Parameters: {parameters}")
        context._query_start_time = time.time()

@event.listens_for(engine, "after_cursor_execute")
def receive_after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    """Log SQL execution time in debug mode."""
    if settings.DEBUG and logger.isEnabledFor(logging.DEBUG) and hasattr(context, '_query_start_time'):
        execution_time = time.time() - context._query_start_time
        logger.debug(f"SQL execution time: {execution_time:.4f}s")

# =============================================================================
# REDIS CONFIGURATION
# =============================================================================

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

# =============================================================================
# DATABASE DEPENDENCIES AND SESSION MANAGEMENT
# =============================================================================

def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency for getting database session.
    
    Yields:
        Session: Database session that will be automatically closed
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

@contextmanager
def get_db_session() -> Generator[Session, None, None]:
    """
    Context manager for database sessions with automatic commit/rollback.
    
    Yields:
        Session: Database session
    """
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception as e:
        logger.error(f"Database transaction error: {e}")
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

# =============================================================================
# REDIS DEPENDENCY
# =============================================================================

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

# =============================================================================
# TRANSACTION MANAGEMENT
# =============================================================================

class TransactionManager:
    """Database transaction management utilities."""
    
    def __init__(self, db: Optional[Session] = None):
        """
        Initialize transaction manager.
        
        Args:
            db: Optional existing database session
        """
        self.db = db
        self._owns_session = db is None
    
    def __enter__(self) -> Session:
        """Enter transaction context."""
        if self._owns_session:
            self.db = SessionLocal()
        return self.db
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Exit transaction context with commit/rollback handling."""
        if self._owns_session and self.db:
            try:
                if exc_type is None:
                    self.db.commit()
                    logger.debug("Transaction committed successfully")
                else:
                    self.db.rollback()
                    logger.error(f"Transaction rolled back due to {exc_type.__name__}: {exc_val}")
            except Exception as e:
                logger.error(f"Error in transaction cleanup: {e}")
                self.db.rollback()
                raise
            finally:
                self.db.close()

# =============================================================================
# DATABASE MANAGER
# =============================================================================

class DatabaseManager:
    """Database management and utility functions."""
    
    @staticmethod
    def create_tables():
        """Create all database tables."""
        try:
            # Use text() for SQLAlchemy 2.0 compatibility
            from sqlalchemy import text
            
            # Test connection first
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            
            # Create all tables using the imported ModelBase
            ModelBase.metadata.create_all(bind=engine)
            logger.info("Database tables created successfully")
            
            # Verify tables were created
            from sqlalchemy import inspect
            inspector = inspect(engine)
            tables = inspector.get_table_names()
            logger.info(f"Created tables: {tables}")
            
        except Exception as e:
            logger.error(f"Failed to create database tables: {e}")
            raise
    
    @staticmethod
    def drop_tables():
        """Drop all database tables."""
        try:
            ModelBase.metadata.drop_all(bind=engine)
            logger.info("Database tables dropped successfully")
        except Exception as e:
            logger.error(f"Failed to drop database tables: {e}")
            raise
    
    @staticmethod
    def check_connection() -> bool:
        """Check database connection health."""
        try:
            from sqlalchemy import text
            with get_db_session() as db:
                db.execute(text("SELECT 1"))
            logger.info("Database connection check successful")
            return True
        except Exception as e:
            logger.error(f"Database connection check failed: {e}")
            return False
    
    @staticmethod
    def get_connection_pool_status() -> Dict[str, Any]:
        """
        Get connection pool status information.
        
        Returns:
            Dict: Pool status information
        """
        try:
            pool = engine.pool
            return {
                "pool_size": pool.size(),
                "checked_in_connections": pool.checkedin(),
                "checked_out_connections": pool.checkedout(),
                "overflow_connections": pool.overflow(),
                "invalid_connections": getattr(pool, 'invalid', 0)
            }
        except Exception as e:
            logger.error(f"Error getting pool status: {e}")
            return {"error": str(e)}
    
    @staticmethod
    def get_table_names() -> List[str]:
        """
        Get list of all table names in the database.
        
        Returns:
            List[str]: List of table names
        """
        try:
            return engine.table_names()
        except Exception as e:
            logger.error(f"Failed to get table names: {e}")
            return []

# =============================================================================
# DATABASE MAINTENANCE
# =============================================================================

class DatabaseMaintenance:
    """Database maintenance and monitoring utilities."""
    
    @staticmethod
    def vacuum_database():
        """Perform database vacuum operation (PostgreSQL specific)."""
        try:
            with engine.connect() as conn:
                # Note: VACUUM cannot be run inside a transaction
                conn.execute("VACUUM ANALYZE")
                logger.info("Database vacuum completed successfully")
        except Exception as e:
            logger.error(f"Database vacuum failed: {e}")
    
    @staticmethod
    def get_table_sizes() -> List[Dict[str, Any]]:
        """
        Get table sizes in the database (PostgreSQL specific).
        
        Returns:
            List[Dict]: Table size information
        """
        try:
            with get_db_session() as db:
                result = db.execute("""
                    SELECT 
                        schemaname,
                        tablename,
                        pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size,
                        pg_total_relation_size(schemaname||'.'||tablename) as size_bytes
                    FROM pg_tables 
                    WHERE schemaname = 'public'
                    ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC
                """)
                
                return [
                    {
                        "schema": row[0],
                        "table": row[1],
                        "size": row[2],
                        "size_bytes": row[3]
                    }
                    for row in result
                ]
        except Exception as e:
            logger.error(f"Error getting table sizes: {e}")
            return []
    
    @staticmethod
    def get_database_stats() -> Dict[str, Any]:
        """Get general database statistics."""
        try:
            from sqlalchemy import text
            with get_db_session() as db:
                # Get database size
                size_result = db.execute(text("SELECT pg_size_pretty(pg_database_size(current_database()))"))
                database_size = size_result.scalar()
                
                # Get connection count
                conn_result = db.execute(text("""
                    SELECT count(*) FROM pg_stat_activity 
                    WHERE datname = current_database()
                """))
                connection_count = conn_result.scalar()
                
                return {
                    "database_size": database_size,
                    "active_connections": connection_count,
                    "pool_status": DatabaseManager.get_connection_pool_status()
                }
        except Exception as e:
            logger.error(f"Error getting database stats: {e}")
            return {"error": str(e)}

# =============================================================================
# DATABASE HEALTH MONITORING
# =============================================================================

class DatabaseHealthMonitor:
    """Monitor database health and performance."""
    
    @staticmethod
    def check_slow_queries(threshold_seconds: float = 1.0) -> List[Dict[str, Any]]:
        """
        Check for slow queries (PostgreSQL specific).
        
        Args:
            threshold_seconds: Threshold for slow query detection
            
        Returns:
            List[Dict]: Slow queries information
        """
        try:
            with get_db_session() as db:
                result = db.execute(f"""
                    SELECT 
                        query,
                        calls,
                        total_time,
                        mean_time,
                        max_time
                    FROM pg_stat_statements 
                    WHERE mean_time > {threshold_seconds * 1000}
                    ORDER BY mean_time DESC
                    LIMIT 10
                """)
                
                return [
                    {
                        "query": row[0],
                        "calls": row[1],
                        "total_time": row[2],
                        "mean_time": row[3],
                        "max_time": row[4]
                    }
                    for row in result
                ]
        except Exception as e:
            logger.error(f"Error checking slow queries: {e}")
            return []
    
    @staticmethod
    def check_database_locks() -> List[Dict[str, Any]]:
        """
        Check for database locks (PostgreSQL specific).
        
        Returns:
            List[Dict]: Current locks information
        """
        try:
            with get_db_session() as db:
                result = db.execute("""
                    SELECT 
                        l.pid,
                        l.mode,
                        l.locktype,
                        l.relation::regclass,
                        l.granted,
                        a.query
                    FROM pg_locks l
                    LEFT JOIN pg_stat_activity a ON l.pid = a.pid
                    WHERE l.granted = false
                """)
                
                return [
                    {
                        "pid": row[0],
                        "mode": row[1],
                        "locktype": row[2],
                        "relation": row[3],
                        "granted": row[4],
                        "query": row[5]
                    }
                    for row in result
                ]
        except Exception as e:
            logger.error(f"Error checking database locks: {e}")
            return []

# =============================================================================
# BULK OPERATIONS
# =============================================================================

class BulkOperations:
    """Utilities for bulk database operations."""
    
    @staticmethod
    def bulk_insert_mappings(db: Session, model_class, mappings: List[Dict]):
        """
        Perform bulk insert using mappings.
        
        Args:
            db: Database session
            model_class: SQLAlchemy model class
            mappings: List of dictionaries with data
        """
        try:
            db.bulk_insert_mappings(model_class, mappings)
            db.commit()
            logger.info(f"Bulk inserted {len(mappings)} records")
        except Exception as e:
            logger.error(f"Bulk insert failed: {e}")
            db.rollback()
            raise
    
    @staticmethod
    def bulk_update_mappings(db: Session, model_class, mappings: List[Dict]):
        """
        Perform bulk update using mappings.
        
        Args:
            db: Database session
            model_class: SQLAlchemy model class
            mappings: List of dictionaries with data (must include 'id')
        """
        try:
            db.bulk_update_mappings(model_class, mappings)
            db.commit()
            logger.info(f"Bulk updated {len(mappings)} records")
        except Exception as e:
            logger.error(f"Bulk update failed: {e}")
            db.rollback()
            raise

# =============================================================================
# REDIS MANAGER
# =============================================================================

class RedisManager:
    """Redis management utilities."""
    
    @staticmethod
    async def check_connection() -> bool:
        """
        Check Redis connection health.
        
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
    async def get_info() -> Dict[str, Any]:
        """
        Get Redis server information.
        
        Returns:
            Dict: Redis server info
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
    async def get_memory_usage() -> Dict[str, Any]:
        """
        Get Redis memory usage information.
        
        Returns:
            Dict: Memory usage information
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

# =============================================================================
# CACHE MANAGER
# =============================================================================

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
        except Exception as e:
            logger.error(f"Cache set with lock error for key {key}: {e}")
            return False

# Global cache manager instance
cache_manager = CacheManager()

# =============================================================================
# HEALTH CHECK FUNCTIONS
# =============================================================================

async def check_database_health() -> Dict[str, Any]:
    """
    Check database health.
    
    Returns:
        Dict: Health status information
    """
    try:
        db_manager = DatabaseManager()
        is_connected = db_manager.check_connection()
        
        health_info = {
            "status": "healthy" if is_connected else "unhealthy",
            "connection": is_connected,
            "url": DATABASE_URL.split("@")[-1] if "@" in DATABASE_URL else "masked"
        }
        
        if is_connected:
            health_info["pool_status"] = db_manager.get_connection_pool_status()
        
        return health_info
    except Exception as e:
        return {
            "status": "unhealthy",
            "connection": False,
            "error": str(e)
        }

async def check_redis_health() -> Dict[str, Any]:
    """
    Check Redis health.
    
    Returns:
        Dict: Health status information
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

# =============================================================================
# CONNECTION RETRY UTILITIES
# =============================================================================

def create_engine_with_retry(database_url: str, max_retries: int = 3) -> Optional[Engine]:
    """
    Create database engine with connection retry logic.
    
    Args:
        database_url: Database connection URL
        max_retries: Maximum number of connection retries
        
    Returns:
        SQLAlchemy engine instance or None
    """
    for attempt in range(max_retries):
        try:
            test_engine = create_engine(database_url)
            
            # Test connection
            with test_engine.connect() as conn:
                conn.execute("SELECT 1")
            
            logger.info(f"Database connection successful on attempt {attempt + 1}")
            return test_engine
            
        except Exception as e:
            logger.warning(f"Database connection attempt {attempt + 1} failed: {e}")
            
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt  # Exponential backoff
                logger.info(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                logger.error("All database connection attempts failed")
                raise
    
    return None

# =============================================================================
# INITIALIZATION UTILITIES
# =============================================================================

def init_database():
    """Initialize database tables if they don't exist."""
    try:
        # Create all tables using ModelBase instead of Base
        ModelBase.metadata.create_all(bind=engine)
        logger.info("Database initialized successfully")
        
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        raise

# =============================================================================
# CLI UTILITIES
# =============================================================================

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
            
            elif command == "vacuum":
                DatabaseMaintenance.vacuum_database()
                print("Database vacuum completed")
            
            elif command == "stats":
                stats = DatabaseMaintenance.get_database_stats()
                print(f"Database Statistics: {stats}")
            
            elif command == "table-sizes":
                sizes = DatabaseMaintenance.get_table_sizes()
                print("Table Sizes:")
                for table_info in sizes:
                    print(f"  {table_info['table']}: {table_info['size']}")
            
            elif command == "slow-queries":
                slow_queries = DatabaseHealthMonitor.check_slow_queries()
                print(f"Slow Queries: {slow_queries}")
            
            else:
                print("Usage: python database_config.py [check-db|check-redis|create-tables|drop-tables|vacuum|stats|table-sizes|slow-queries]")
        else:
            # Run health checks
            print("Database Health:", await check_database_health())
            print("Redis Health:", await check_redis_health())
    
    asyncio.run(main())