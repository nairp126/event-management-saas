"""
Configuration entrypoints for the Event Management SaaS backend.

Convenience exports for settings, database, caching and logging setup.
"""

from .settings import (
    Settings,
    get_settings,
    settings,
    print_settings,
    validate_aws_connectivity,
)

from .database import (
    Base,
    SessionLocal,
    engine,
    get_db,
    get_async_db,
    get_redis,
    DatabaseManager,
    RedisManager,
    TransactionManager,
    CacheManager,
    cache_manager,
    check_database_health,
    check_redis_health,
)

from .logging import setup_logging

__all__ = [
    # Settings
    "Settings",
    "get_settings",
    "settings",
    "print_settings",
    "validate_aws_connectivity",
    # Database / Cache
    "Base",
    "SessionLocal",
    "engine",
    "get_db",
    "get_async_db",
    "get_redis",
    "DatabaseManager",
    "RedisManager",
    "TransactionManager",
    "CacheManager",
    "cache_manager",
    "check_database_health",
    "check_redis_health",
    # Logging
    "setup_logging",
]