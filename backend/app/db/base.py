"""Database base classes and declarative base.

This module re-exports Base and mixins from app.models.base for backward compatibility.
The single source of truth is app.models.base.
"""

import uuid
from datetime import datetime
from typing import Any, Dict, Optional, Type, TypeVar, Generic

from sqlalchemy import Column, String, DateTime, Boolean, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Session

# Import Base from single source of truth
from app.models.base import Base, BaseModel as BaseModelFromModels, SlugMixin as SlugMixinFromModels

# Type variable for generic model operations
ModelType = TypeVar("ModelType", bound="DatabaseModel")

class DatabaseModel(Base):
    """Abstract base model with common fields and methods."""
    
    __abstract__ = True
    
    # Primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Soft delete
    is_deleted = Column(Boolean, default=False, nullable=False, index=True)
    deleted_at = Column(DateTime, nullable=True)
    
    # Audit fields
    created_by = Column(String(36), nullable=True, index=True)  # User ID who created
    updated_by = Column(String(36), nullable=True)  # User ID who last updated
    deleted_by = Column(String(36), nullable=True)  # User ID who deleted
    
    # Optional metadata
    metadata_json = Column(Text, nullable=True)  # JSON string for additional metadata
    
    def __repr__(self) -> str:
        """String representation of model."""
        return f"<{self.__class__.__name__}(id={self.id})>"
    
    def to_dict(self, include_relationships: bool = False) -> Dict[str, Any]:
        """
        Convert model instance to dictionary.
        
        Args:
            include_relationships: Whether to include relationship data
            
        Returns:
            Dictionary representation of the model
        """
        result = {}
        
        for column in self.__table__.columns:
            value = getattr(self, column.name)
            
            # Convert UUID to string
            if isinstance(value, uuid.UUID):
                value = str(value)
            # Convert datetime to ISO format
            elif isinstance(value, datetime):
                value = value.isoformat()
            
            result[column.name] = value
        
        if include_relationships:
            for relationship in self.__mapper__.relationships:
                related_obj = getattr(self, relationship.key)
                
                if related_obj is None:
                    result[relationship.key] = None
                elif hasattr(related_obj, 'to_dict'):
                    if isinstance(related_obj, list):
                        result[relationship.key] = [
                            obj.to_dict() for obj in related_obj
                        ]
                    else:
                        result[relationship.key] = related_obj.to_dict()
                else:
                    result[relationship.key] = str(related_obj)
        
        return result
    
    def soft_delete(self, deleted_by: Optional[str] = None) -> None:
        """
        Perform soft delete on the model.
        
        Args:
            deleted_by: User ID who performed the deletion
        """
        self.is_deleted = True
        self.deleted_at = datetime.utcnow()
        self.deleted_by = deleted_by
    
    def restore(self, updated_by: Optional[str] = None) -> None:
        """
        Restore soft-deleted model.
        
        Args:
            updated_by: User ID who performed the restoration
        """
        self.is_deleted = False
        self.deleted_at = None
        self.deleted_by = None
        self.updated_by = updated_by
        self.updated_at = datetime.utcnow()
    
    def update_fields(self, **kwargs) -> None:
        """
        Update multiple fields at once.
        
        Args:
            **kwargs: Fields to update
        """
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        
        self.updated_at = datetime.utcnow()
    
    @classmethod
    def get_table_name(cls) -> str:
        """Get the table name for this model."""
        return cls.__tablename__
    
    @classmethod
    def get_columns(cls) -> list:
        """Get list of column names for this model."""
        return [column.name for column in cls.__table__.columns]

class TenantMixin:
    """Mixin for multi-tenant models."""
    
    organization_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    
    @classmethod
    def for_organization(cls, db: Session, organization_id: str, **filters):
        """
        Query builder for organization-scoped queries.
        
        Args:
            db: Database session
            organization_id: Organization ID to filter by
            **filters: Additional filters
            
        Returns:
            Query object filtered by organization
        """
        query = db.query(cls).filter(
            cls.organization_id == organization_id,
            cls.is_deleted == False
        )
        
        # Apply additional filters
        for key, value in filters.items():
            if hasattr(cls, key):
                query = query.filter(getattr(cls, key) == value)
        
        return query

# Re-export SlugMixin from models/base.py - do not redefine to avoid duplicates
SlugMixin = SlugMixinFromModels


class TimestampMixin:
    """Mixin for models that need additional timestamp tracking."""
    
    first_seen_at = Column(DateTime, nullable=True)
    last_seen_at = Column(DateTime, nullable=True)
    
    def update_last_seen(self) -> None:
        """Update last seen timestamp."""
        now = datetime.utcnow()
        self.last_seen_at = now
        
        if not self.first_seen_at:
            self.first_seen_at = now

class StatusMixin:
    """Mixin for models with status tracking."""
    
    status = Column(String(50), default="active", nullable=False, index=True)
    status_changed_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    status_changed_by = Column(String(36), nullable=True)
    
    def change_status(self, new_status: str, changed_by: Optional[str] = None) -> None:
        """
        Change status with timestamp tracking.
        
        Args:
            new_status: New status value
            changed_by: User ID who changed the status
        """
        if self.status != new_status:
            self.status = new_status
            self.status_changed_at = datetime.utcnow()
            self.status_changed_by = changed_by

class VersionMixin:
    """Mixin for models with version tracking."""
    
    version = Column(String(20), default="1.0", nullable=False)
    version_updated_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    def increment_version(self) -> None:
        """Increment version number."""
        try:
            # Simple version incrementing (1.0 -> 1.1, 1.9 -> 2.0, etc.)
            major, minor = map(int, self.version.split('.'))
            
            minor += 1
            if minor >= 10:
                major += 1
                minor = 0
            
            self.version = f"{major}.{minor}"
            self.version_updated_at = datetime.utcnow()
            
        except (ValueError, AttributeError):
            # Fallback to simple increment
            self.version = "1.1"
            self.version_updated_at = datetime.utcnow()

# Generic CRUD operations
class CRUDBase(Generic[ModelType]):
    """Base CRUD operations for database models."""
    
    def __init__(self, model: Type[ModelType]):
        """
        Initialize CRUD operations for a model.
        
        Args:
            model: SQLAlchemy model class
        """
        self.model = model
    
    def get(self, db: Session, id: Any) -> Optional[ModelType]:
        """
        Get model by ID.
        
        Args:
            db: Database session
            id: Model ID
            
        Returns:
            Model instance or None
        """
        return db.query(self.model).filter(
            self.model.id == id,
            self.model.is_deleted == False
        ).first()
    
    def get_multi(
        self, 
        db: Session, 
        skip: int = 0, 
        limit: int = 100,
        filters: Optional[Dict[str, Any]] = None
    ) -> list[ModelType]:
        """
        Get multiple models with pagination.
        
        Args:
            db: Database session
            skip: Number of records to skip
            limit: Maximum number of records to return
            filters: Optional filters to apply
            
        Returns:
            List of model instances
        """
        query = db.query(self.model).filter(self.model.is_deleted == False)
        
        # Apply filters
        if filters:
            for key, value in filters.items():
                if hasattr(self.model, key):
                    query = query.filter(getattr(self.model, key) == value)
        
        return query.offset(skip).limit(limit).all()
    
    def create(self, db: Session, obj_in: Dict[str, Any], created_by: Optional[str] = None) -> ModelType:
        """
        Create new model instance.
        
        Args:
            db: Database session
            obj_in: Data for creating the model
            created_by: User ID who created the record
            
        Returns:
            Created model instance
        """
        obj_data = obj_in.copy()
        if created_by:
            obj_data["created_by"] = created_by
            
        db_obj = self.model(**obj_data)
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        
        return db_obj
    
    def update(
        self, 
        db: Session, 
        db_obj: ModelType, 
        obj_in: Dict[str, Any],
        updated_by: Optional[str] = None
    ) -> ModelType:
        """
        Update model instance.
        
        Args:
            db: Database session
            db_obj: Model instance to update
            obj_in: Updated data
            updated_by: User ID who updated the record
            
        Returns:
            Updated model instance
        """
        obj_data = obj_in.copy()
        
        for field, value in obj_data.items():
            if hasattr(db_obj, field):
                setattr(db_obj, field, value)
        
        if updated_by:
            db_obj.updated_by = updated_by
        
        db_obj.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(db_obj)
        
        return db_obj
    
    def remove(self, db: Session, id: Any, deleted_by: Optional[str] = None) -> Optional[ModelType]:
        """
        Soft delete model instance.
        
        Args:
            db: Database session
            id: Model ID
            deleted_by: User ID who deleted the record
            
        Returns:
            Deleted model instance or None
        """
        obj = self.get(db, id)
        if obj:
            obj.soft_delete(deleted_by)
            db.commit()
            return obj
        return None
    
    def count(self, db: Session, filters: Optional[Dict[str, Any]] = None) -> int:
        """
        Count model instances.
        
        Args:
            db: Database session
            filters: Optional filters to apply
            
        Returns:
            Count of matching records
        """
        query = db.query(self.model).filter(self.model.is_deleted == False)
        
        # Apply filters
        if filters:
            for key, value in filters.items():
                if hasattr(self.model, key):
                    query = query.filter(getattr(self.model, key) == value)
        
        return query.count()
    
    def exists(self, db: Session, id: Any) -> bool:
        """
        Check if model instance exists.
        
        Args:
            db: Database session
            id: Model ID
            
        Returns:
            True if exists, False otherwise
        """
        return self.get(db, id) is not None

# Database utilities
class DatabaseUtils:
    """Utility functions for database operations."""
    
    @staticmethod
    def create_all_tables(engine):
        """Create all database tables."""
        Base.metadata.create_all(bind=engine)
    
    @staticmethod
    def drop_all_tables(engine):
        """Drop all database tables."""
        Base.metadata.drop_all(bind=engine)
    
    @staticmethod
    def get_table_names(engine):
        """Get all table names in the database."""
        return Base.metadata.tables.keys()
    
    @staticmethod
    def truncate_table(db: Session, model_class):
        """Truncate a table (remove all data)."""
        db.query(model_class).delete()
        db.commit()
    
    @staticmethod
    def bulk_insert(db: Session, model_class, data: list[Dict[str, Any]]):
        """
        Bulk insert data into a table.
        
        Args:
            db: Database session
            model_class: SQLAlchemy model class
            data: List of dictionaries with model data
        """
        instances = [model_class(**item) for item in data]
        db.bulk_save_objects(instances)
        db.commit()
    
    @staticmethod
    def execute_raw_sql(db: Session, sql: str, params: Optional[Dict[str, Any]] = None):
        """
        Execute raw SQL query.
        
        Args:
            db: Database session
            sql: SQL query string
            params: Optional query parameters
            
        Returns:
            Query result
        """
        from sqlalchemy import text
        return db.execute(text(sql), params or {})