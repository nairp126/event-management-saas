"""
Base model classes for SQLAlchemy models.

This module provides base classes with common fields and functionality
for all database models in the Event Management SaaS application.
"""

import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import Column, String, DateTime, Boolean, Text, func, JSON, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.ext.declarative import as_declarative, declared_attr
from sqlalchemy.orm import Session

# JSON type that uses JSONB on PostgreSQL and JSON on others (SQLite)
PyJson = JSON().with_variant(JSONB, "postgresql")


@as_declarative()
class Base:
    """Base class for all database models."""
    
    id: Any
    __name__: str
    
    # Generate __tablename__ automatically
    @declared_attr
    def __tablename__(cls) -> str:
        return cls.__name__.lower()


class BaseModel(Base):
    """
    Base model with common fields for all entities.
    
    Includes:
    - UUID primary key
    - Created/updated timestamps
    - Soft delete functionality
    - Common utility methods
    """
    
    __abstract__ = True
    
    # Primary key - UUID for better security and distribution
    # Note: primary_key=True automatically creates an index, no need for index=True
    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        doc="Unique identifier for the record"
    )
    
    # Audit fields
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        doc="Timestamp when the record was created"
    )
    
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
        doc="Timestamp when the record was last updated"
    )
    
    # Soft delete
    is_active = Column(
        Boolean,
        default=True,
        nullable=False,
        doc="Whether the record is active (not soft-deleted)"
    )
    
    # Metadata fields
    created_by = Column(
        UUID(as_uuid=True),
        nullable=True,
        doc="ID of the user who created this record"
    )
    
    updated_by = Column(
        UUID(as_uuid=True),
        nullable=True,
        doc="ID of the user who last updated this record"
    )
    
    # Optional metadata
    metadata_json = Column(
        Text,
        nullable=True,
        doc="JSON field for storing additional metadata"
    )
    
    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}(id={self.id})>"
    
    def to_dict(self, include_relationships: bool = False) -> Dict[str, Any]:
        """
        Convert model instance to dictionary.
        
        Args:
            include_relationships: Whether to include relationship data
            
        Returns:
            Dict[str, Any]: Dictionary representation of the model
        """
        result = {}
        
        # Include column values
        for column in self.__table__.columns:
            value = getattr(self, column.name)
            
            # Handle UUID serialization
            if isinstance(value, uuid.UUID):
                value = str(value)
            # Handle datetime serialization
            elif isinstance(value, datetime):
                value = value.isoformat()
            
            result[column.name] = value
        
        # Include relationships if requested
        if include_relationships:
            for relationship in self.__mapper__.relationships:
                rel_value = getattr(self, relationship.key)
                
                if rel_value is not None:
                    if hasattr(rel_value, '__iter__') and not isinstance(rel_value, str):
                        # One-to-many or many-to-many relationship
                        result[relationship.key] = [
                            item.to_dict() if hasattr(item, 'to_dict') else str(item)
                            for item in rel_value
                        ]
                    else:
                        # One-to-one or many-to-one relationship
                        result[relationship.key] = (
                            rel_value.to_dict() if hasattr(rel_value, 'to_dict') else str(rel_value)
                        )
        
        return result
    
    def update_from_dict(self, data: Dict[str, Any], exclude: Optional[set] = None) -> None:
        """
        Update model instance from dictionary.
        
        Args:
            data: Dictionary with field values
            exclude: Set of field names to exclude from update
        """
        exclude = exclude or {'id', 'created_at', 'created_by'}
        
        for key, value in data.items():
            if key not in exclude and hasattr(self, key):
                setattr(self, key, value)
        
        self.updated_at = datetime.utcnow()
    
    def soft_delete(self, deleted_by: Optional[uuid.UUID] = None) -> None:
        """
        Soft delete the record.
        
        Args:
            deleted_by: ID of the user performing the deletion
        """
        self.is_active = False
        self.updated_at = datetime.utcnow()
        if deleted_by:
            self.updated_by = deleted_by
    
    def restore(self, restored_by: Optional[uuid.UUID] = None) -> None:
        """
        Restore a soft-deleted record.
        
        Args:
            restored_by: ID of the user performing the restoration
        """
        self.is_active = True
        self.updated_at = datetime.utcnow()
        if restored_by:
            self.updated_by = restored_by
    
    @classmethod
    def create(cls, db: Session, **kwargs) -> "BaseModel":
        """
        Create a new instance and save to database.
        
        Args:
            db: Database session
            **kwargs: Field values for the new instance
            
        Returns:
            BaseModel: Created instance
        """
        instance = cls(**kwargs)
        db.add(instance)
        db.commit()
        db.refresh(instance)
        return instance
    
    @classmethod
    def get_by_id(cls, db: Session, record_id: uuid.UUID, include_inactive: bool = False) -> Optional["BaseModel"]:
        """
        Get record by ID.
        
        Args:
            db: Database session
            record_id: Record ID to find
            include_inactive: Whether to include soft-deleted records
            
        Returns:
            Optional[BaseModel]: Found record or None
        """
        query = db.query(cls).filter(cls.id == record_id)
        
        if not include_inactive:
            query = query.filter(cls.is_active == True)
        
        return query.first()
    
    @classmethod
    def get_active(cls, db: Session):
        """
        Get query for active records only.
        
        Args:
            db: Database session
            
        Returns:
            Query for active records
        """
        return db.query(cls).filter(cls.is_active == True)
    
    @classmethod
    def get_all(cls, db: Session, include_inactive: bool = False):
        """
        Get query for all records.
        
        Args:
            db: Database session
            include_inactive: Whether to include soft-deleted records
            
        Returns:
            Query for records
        """
        query = db.query(cls)
        
        if not include_inactive:
            query = query.filter(cls.is_active == True)
        
        return query
    
    def save(self, db: Session) -> "BaseModel":
        """
        Save the instance to database.
        
        Args:
            db: Database session
            
        Returns:
            BaseModel: Saved instance
        """
        db.add(self)
        db.commit()
        db.refresh(self)
        return self
    
    def delete(self, db: Session, hard_delete: bool = False) -> None:
        """
        Delete the record.
        
        Args:
            db: Database session
            hard_delete: Whether to permanently delete or soft delete
        """
        if hard_delete:
            db.delete(self)
        else:
            self.soft_delete()
        
        db.commit()


class TenantMixin:
    """
    Mixin for multi-tenant models.
    
    Adds tenant/organization isolation to models.
    """
    
    tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="ID of the tenant/organization that owns this record"
    )
    
    @classmethod
    def get_by_tenant(cls, db: Session, tenant_id: uuid.UUID, include_inactive: bool = False):
        """
        Get records for a specific tenant.
        
        Args:
            db: Database session
            tenant_id: Tenant ID to filter by
            include_inactive: Whether to include soft-deleted records
            
        Returns:
            Query filtered by tenant
        """
        query = db.query(cls).filter(cls.tenant_id == tenant_id)
        
        if not include_inactive:
            query = query.filter(cls.is_active == True)
        
        return query
    
    @classmethod
    def get_by_id_and_tenant(
        cls, 
        db: Session, 
        record_id: uuid.UUID, 
        tenant_id: uuid.UUID,
        include_inactive: bool = False
    ) -> Optional["TenantMixin"]:
        """
        Get record by ID and tenant (for security).
        
        Args:
            db: Database session
            record_id: Record ID to find
            tenant_id: Tenant ID to filter by
            include_inactive: Whether to include soft-deleted records
            
        Returns:
            Optional[TenantMixin]: Found record or None
        """
        query = db.query(cls).filter(
            cls.id == record_id,
            cls.tenant_id == tenant_id
        )
        
        if not include_inactive:
            query = query.filter(cls.is_active == True)
        
        return query.first()


class TimestampMixin:
    """
    Mixin for models that need only timestamp tracking.
    """
    
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
    
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )


class SlugMixin:
    """
    Mixin for models that need URL-friendly slugs.
    """
    
    @declared_attr
    def slug(cls):
        return Column(
            String(100),
            nullable=False,
            # index=True removed to avoid duplicate index error in tests
            doc="URL-friendly identifier"
        )
    
    @classmethod
    def get_by_slug(cls, db: Session, slug: str, include_inactive: bool = False) -> Optional["SlugMixin"]:
        """
        Get record by slug.
        
        Args:
            db: Database session
            slug: Slug to find
            include_inactive: Whether to include soft-deleted records
            
        Returns:
            Optional[SlugMixin]: Found record or None
        """
        query = db.query(cls).filter(cls.slug == slug)
        
        if not include_inactive:
            query = query.filter(cls.is_active == True)
        
        return query.first()
    
    def generate_slug(self, base_text: str, db: Session) -> str:
        """
        Generate a unique slug based on text.
        
        Args:
            base_text: Base text to create slug from
            db: Database session
            
        Returns:
            str: Unique slug
        """
        import re
        from unidecode import unidecode
        
        # Convert to ASCII and lowercase
        slug_base = unidecode(base_text).lower()
        
        # Replace non-alphanumeric characters with hyphens
        slug_base = re.sub(r'[^a-z0-9]+', '-', slug_base)
        
        # Remove leading/trailing hyphens
        slug_base = slug_base.strip('-')
        
        # Truncate if too long
        slug_base = slug_base[:80]
        
        # Ensure uniqueness
        slug = slug_base
        counter = 1
        
        while self.get_by_slug(db, slug):
            slug = f"{slug_base}-{counter}"
            counter += 1
        
        return slug