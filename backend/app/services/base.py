"""
Base service class with common functionality.

This module provides a base class for all service layer implementations
with common database operations, error handling, and utility methods.
"""

import uuid
import logging
from typing import Any, Dict, List, Optional, Type, TypeVar, Generic, Union
from datetime import datetime, timedelta

from sqlalchemy.orm import Session, Query
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy import and_, or_, func, desc, asc
from pydantic import BaseModel

from app.core.exceptions import *
from app.models.base import BaseModel as DBBaseModel
from app.config.database import sync_cache_manager

# Type variables for generic operations
ModelType = TypeVar("ModelType", bound=DBBaseModel)
CreateSchemaType = TypeVar("CreateSchemaType", bound=BaseModel)
UpdateSchemaType = TypeVar("UpdateSchemaType", bound=BaseModel)

logger = logging.getLogger(__name__)


class BaseService(Generic[ModelType, CreateSchemaType, UpdateSchemaType]):
    """
    Base service class with common CRUD operations and utilities.
    
    This class provides a foundation for all service implementations with:
    - Generic CRUD operations
    - Error handling and logging
    - Caching support
    - Pagination utilities
    - Multi-tenant support
    """
    
    def __init__(self, db: Session, model: Type[ModelType]):
        self.db = db
        self.model = model
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
    
    # Base CRUD Operations
    def get(self, id: uuid.UUID, tenant_id: Optional[uuid.UUID] = None) -> Optional[ModelType]:
        """
        Get a single record by ID.
        
        Args:
            id: Record ID
            tenant_id: Tenant ID for multi-tenant models
            
        Returns:
            Optional[ModelType]: Found record or None
        """
        try:
            query = self.db.query(self.model).filter(self.model.id == id)
            
            # Add tenant filter if applicable
            if tenant_id and hasattr(self.model, 'tenant_id'):
                query = query.filter(self.model.tenant_id == tenant_id)
            
            # Filter active records by default
            if hasattr(self.model, 'is_active'):
                query = query.filter(self.model.is_active == True)
            
            return query.first()
        
        except SQLAlchemyError as e:
            self.logger.error(f"Error getting {self.model.__name__} by ID {id}: {e}")
            raise DatabaseException("get_by_id", str(e))
    
    def get_multi(
        self,
        skip: int = 0,
        limit: int = 100,
        tenant_id: Optional[uuid.UUID] = None,
        filters: Optional[Dict[str, Any]] = None,
        order_by: Optional[str] = None,
        include_inactive: bool = False
    ) -> List[ModelType]:
        """
        Get multiple records with filtering and pagination.
        
        Args:
            skip: Number of records to skip
            limit: Maximum number of records to return
            tenant_id: Tenant ID for filtering
            filters: Dictionary of filter conditions
            order_by: Field to order by
            include_inactive: Whether to include inactive records
            
        Returns:
            List[ModelType]: List of found records
        """
        try:
            query = self._build_query(tenant_id, filters, include_inactive)
            
            # Apply ordering
            if order_by:
                if order_by.startswith('-'):
                    field = order_by[1:]
                    if hasattr(self.model, field):
                        query = query.order_by(desc(getattr(self.model, field)))
                else:
                    if hasattr(self.model, order_by):
                        query = query.order_by(asc(getattr(self.model, order_by)))
            else:
                # Default ordering by created_at desc
                if hasattr(self.model, 'created_at'):
                    query = query.order_by(desc(self.model.created_at))
            
            return query.offset(skip).limit(limit).all()
        
        except SQLAlchemyError as e:
            self.logger.error(f"Error getting multiple {self.model.__name__} records: {e}")
            raise DatabaseException("get_multi", str(e))
    
    def count(
        self,
        tenant_id: Optional[uuid.UUID] = None,
        filters: Optional[Dict[str, Any]] = None,
        include_inactive: bool = False
    ) -> int:
        """
        Count records with filtering.
        
        Args:
            tenant_id: Tenant ID for filtering
            filters: Dictionary of filter conditions
            include_inactive: Whether to include inactive records
            
        Returns:
            int: Number of records matching criteria
        """
        try:
            query = self._build_query(tenant_id, filters, include_inactive)
            return query.count()
        
        except SQLAlchemyError as e:
            self.logger.error(f"Error counting {self.model.__name__} records: {e}")
            raise DatabaseException("count", str(e))
    
    def create(
        self,
        obj_in: Union[CreateSchemaType, Dict[str, Any]],
        tenant_id: Optional[uuid.UUID] = None,
        created_by: Optional[uuid.UUID] = None
    ) -> ModelType:
        """
        Create a new record.
        
        Args:
            obj_in: Creation data (Pydantic model or dict)
            tenant_id: Tenant ID for multi-tenant models
            created_by: User ID who created the record
            
        Returns:
            ModelType: Created record
        """
        try:
            # Convert Pydantic model to dict if needed
            if isinstance(obj_in, BaseModel):
                obj_data = obj_in.dict()
            else:
                obj_data = obj_in
            
            # Add tenant_id if applicable
            if tenant_id and hasattr(self.model, 'tenant_id'):
                obj_data['tenant_id'] = tenant_id
            
            # Add created_by if applicable
            if created_by and hasattr(self.model, 'created_by'):
                obj_data['created_by'] = created_by
            
            # Create the record
            db_obj = self.model(**obj_data)
            self.db.add(db_obj)
            self.db.commit()
            self.db.refresh(db_obj)
            
            self.logger.info(f"Created {self.model.__name__} with ID {db_obj.id}")
            return db_obj
        
        except IntegrityError as e:
            self.db.rollback()
            self.logger.error(f"Integrity error creating {self.model.__name__}: {e}")
            raise ValidationException("Duplicate or invalid data")
        
        except SQLAlchemyError as e:
            self.db.rollback()
            self.logger.error(f"Error creating {self.model.__name__}: {e}")
            raise DatabaseException("create", str(e))
    
    def update(
        self,
        id: uuid.UUID,
        obj_in: Union[UpdateSchemaType, Dict[str, Any]],
        tenant_id: Optional[uuid.UUID] = None,
        updated_by: Optional[uuid.UUID] = None
    ) -> Optional[ModelType]:
        """
        Update an existing record.
        
        Args:
            id: Record ID to update
            obj_in: Update data (Pydantic model or dict)
            tenant_id: Tenant ID for validation
            updated_by: User ID who updated the record
            
        Returns:
            Optional[ModelType]: Updated record or None if not found
        """
        try:
            # Get existing record
            db_obj = self.get(id, tenant_id)
            if not db_obj:
                return None
            
            # Convert Pydantic model to dict if needed
            if isinstance(obj_in, BaseModel):
                update_data = obj_in.dict(exclude_unset=True)
            else:
                update_data = obj_in
            
            # Remove None values
            update_data = {k: v for k, v in update_data.items() if v is not None}
            
            # Add updated_by if applicable
            if updated_by and hasattr(self.model, 'updated_by'):
                update_data['updated_by'] = updated_by
            
            # Update timestamp if applicable
            if hasattr(self.model, 'updated_at'):
                update_data['updated_at'] = datetime.utcnow()
            
            # Apply updates
            for field, value in update_data.items():
                if hasattr(db_obj, field):
                    setattr(db_obj, field, value)
            
            self.db.commit()
            self.db.refresh(db_obj)
            
            self.logger.info(f"Updated {self.model.__name__} with ID {db_obj.id}")
            return db_obj
        
        except IntegrityError as e:
            self.db.rollback()
            self.logger.error(f"Integrity error updating {self.model.__name__}: {e}")
            raise ValidationException("Duplicate or invalid data")
        
        except SQLAlchemyError as e:
            self.db.rollback()
            self.logger.error(f"Error updating {self.model.__name__}: {e}")
            raise DatabaseException("update", str(e))
    
    def delete(
        self,
        id: uuid.UUID,
        tenant_id: Optional[uuid.UUID] = None,
        deleted_by: Optional[uuid.UUID] = None,
        hard_delete: bool = False
    ) -> bool:
        """
        Delete a record (soft delete by default).
        
        Args:
            id: Record ID to delete
            tenant_id: Tenant ID for validation
            deleted_by: User ID who deleted the record
            hard_delete: Whether to permanently delete the record
            
        Returns:
            bool: True if record was deleted, False if not found
        """
        try:
            # Get existing record
            db_obj = self.get(id, tenant_id)
            if not db_obj:
                return False
            
            if hard_delete:
                # Permanently delete
                self.db.delete(db_obj)
            else:
                # Soft delete
                if hasattr(db_obj, 'is_active'):
                    db_obj.is_active = False
                if hasattr(db_obj, 'updated_by') and deleted_by:
                    db_obj.updated_by = deleted_by
                if hasattr(db_obj, 'updated_at'):
                    db_obj.updated_at = datetime.utcnow()
            
            self.db.commit()
            
            delete_type = "hard deleted" if hard_delete else "soft deleted"
            self.logger.info(f"{delete_type.capitalize()} {self.model.__name__} with ID {id}")
            return True
        
        except SQLAlchemyError as e:
            self.db.rollback()
            self.logger.error(f"Error deleting {self.model.__name__}: {e}")
            raise DatabaseException("delete", str(e))
    
    # Utility Methods
    def _build_query(
        self,
        tenant_id: Optional[uuid.UUID] = None,
        filters: Optional[Dict[str, Any]] = None,
        include_inactive: bool = False
    ) -> Query:
        """
        Build a base query with common filters.
        
        Args:
            tenant_id: Tenant ID for filtering
            filters: Dictionary of filter conditions
            include_inactive: Whether to include inactive records
            
        Returns:
            Query: SQLAlchemy query object
        """
        query = self.db.query(self.model)
        
        # Add tenant filter if applicable
        if tenant_id and hasattr(self.model, 'tenant_id'):
            query = query.filter(self.model.tenant_id == tenant_id)
        
        # Filter active records by default
        if not include_inactive and hasattr(self.model, 'is_active'):
            query = query.filter(self.model.is_active == True)
        
        # Apply custom filters
        if filters:
            for field, value in filters.items():
                if hasattr(self.model, field) and value is not None:
                    if isinstance(value, list):
                        # Handle IN queries
                        query = query.filter(getattr(self.model, field).in_(value))
                    elif isinstance(value, dict):
                        # Handle range queries
                        if 'gte' in value:
                            query = query.filter(getattr(self.model, field) >= value['gte'])
                        if 'lte' in value:
                            query = query.filter(getattr(self.model, field) <= value['lte'])
                        if 'gt' in value:
                            query = query.filter(getattr(self.model, field) > value['gt'])
                        if 'lt' in value:
                            query = query.filter(getattr(self.model, field) < value['lt'])
                    else:
                        # Handle exact matches
                        query = query.filter(getattr(self.model, field) == value)
        
        return query
    
    def _apply_search(self, query: Query, search_term: str, search_fields: List[str]) -> Query:
        """
        Apply search filtering to query.
        
        Args:
            query: Base query
            search_term: Search term
            search_fields: List of fields to search in
            
        Returns:
            Query: Query with search conditions
        """
        if not search_term or not search_fields:
            return query
        
        search_conditions = []
        for field in search_fields:
            if hasattr(self.model, field):
                search_conditions.append(
                    getattr(self.model, field).ilike(f"%{search_term}%")
                )
        
        if search_conditions:
            query = query.filter(or_(*search_conditions))
        
        return query
    
    def get_paginated(
        self,
        page: int = 1,
        size: int = 20,
        tenant_id: Optional[uuid.UUID] = None,
        filters: Optional[Dict[str, Any]] = None,
        search: Optional[str] = None,
        search_fields: Optional[List[str]] = None,
        order_by: Optional[str] = None,
        include_inactive: bool = False
    ) -> Dict[str, Any]:
        """
        Get paginated results with search and filtering.
        
        Args:
            page: Page number (1-based)
            size: Number of records per page
            tenant_id: Tenant ID for filtering
            filters: Dictionary of filter conditions
            search: Search term
            search_fields: List of fields to search in
            order_by: Field to order by
            include_inactive: Whether to include inactive records
            
        Returns:
            Dict[str, Any]: Paginated results with metadata
        """
        # Calculate skip
        skip = (page - 1) * size
        
        # Build base query
        query = self._build_query(tenant_id, filters, include_inactive)
        
        # Apply search
        if search and search_fields:
            query = self._apply_search(query, search, search_fields)
        
        # Get total count
        total = query.count()
        
        # Apply ordering
        if order_by:
            if order_by.startswith('-'):
                field = order_by[1:]
                if hasattr(self.model, field):
                    query = query.order_by(desc(getattr(self.model, field)))
            else:
                if hasattr(self.model, order_by):
                    query = query.order_by(asc(getattr(self.model, order_by)))
        else:
            # Default ordering
            if hasattr(self.model, 'created_at'):
                query = query.order_by(desc(self.model.created_at))
        
        # Get paginated results
        items = query.offset(skip).limit(size).all()
        
        # Calculate pagination metadata
        pages = (total + size - 1) // size  # Ceiling division
        
        return {
            "items": items,
            "total": total,
            "page": page,
            "size": size,
            "pages": pages,
            "has_next": page < pages,
            "has_prev": page > 1
        }
    
    # Caching Methods
    def get_cached(
        self,
        cache_key: str,
        id: uuid.UUID,
        tenant_id: Optional[uuid.UUID] = None,
        ttl: int = 3600
    ) -> Optional[ModelType]:
        """
        Get record with caching support.
        
        Args:
            cache_key: Cache key prefix
            id: Record ID
            tenant_id: Tenant ID
            ttl: Cache TTL in seconds
            
        Returns:
            Optional[ModelType]: Cached or fresh record
        """
        # Try cache first
        cache_key_full = f"{cache_key}:{id}"
        if tenant_id:
            cache_key_full += f":{tenant_id}"
        
        try:
            cached_data = sync_cache_manager.get(cache_key_full)
            if cached_data:
                # Deserialize from cache (implementation depends on cache format)
                self.logger.debug(f"Cache hit for {cache_key_full}")
                # Note: You'll need to implement cache serialization/deserialization
        except Exception as e:
            self.logger.warning(f"Cache get error: {e}")
        
        # Get from database
        record = self.get(id, tenant_id)
        
        # Cache the result
        if record:
            try:
                sync_cache_manager.set(cache_key_full, str(record.id), ttl)
            except Exception as e:
                self.logger.warning(f"Cache set error: {e}")
        
        return record
    
    def invalidate_cache(self, cache_key: str, id: uuid.UUID, tenant_id: Optional[uuid.UUID] = None):
        """
        Invalidate cache for a specific record.
        
        Args:
            cache_key: Cache key prefix
            id: Record ID
            tenant_id: Tenant ID
        """
        cache_key_full = f"{cache_key}:{id}"
        if tenant_id:
            cache_key_full += f":{tenant_id}"
        
        try:
            sync_cache_manager.delete(cache_key_full)
        except Exception as e:
            self.logger.warning(f"Cache invalidation error: {e}")
    
    # Bulk Operations
    def bulk_create(
        self,
        objects_in: List[Union[CreateSchemaType, Dict[str, Any]]],
        tenant_id: Optional[uuid.UUID] = None,
        created_by: Optional[uuid.UUID] = None,
        batch_size: int = 1000
    ) -> List[ModelType]:
        """
        Create multiple records in batches.
        
        Args:
            objects_in: List of creation data
            tenant_id: Tenant ID for multi-tenant models
            created_by: User ID who created the records
            batch_size: Number of records to create per batch
            
        Returns:
            List[ModelType]: List of created records
        """
        created_objects = []
        
        try:
            for i in range(0, len(objects_in), batch_size):
                batch = objects_in[i:i + batch_size]
                batch_objects = []
                
                for obj_data in batch:
                    # Convert Pydantic model to dict if needed
                    if isinstance(obj_data, BaseModel):
                        data = obj_data.dict()
                    else:
                        data = obj_data
                    
                    # Add tenant_id if applicable
                    if tenant_id and hasattr(self.model, 'tenant_id'):
                        data['tenant_id'] = tenant_id
                    
                    # Add created_by if applicable
                    if created_by and hasattr(self.model, 'created_by'):
                        data['created_by'] = created_by
                    
                    batch_objects.append(self.model(**data))
                
                # Add batch to session
                self.db.add_all(batch_objects)
                self.db.commit()
                
                # Refresh objects to get IDs
                for obj in batch_objects:
                    self.db.refresh(obj)
                
                created_objects.extend(batch_objects)
                
                self.logger.info(f"Created batch of {len(batch_objects)} {self.model.__name__} records")
            
            return created_objects
        
        except SQLAlchemyError as e:
            self.db.rollback()
            self.logger.error(f"Error in bulk create for {self.model.__name__}: {e}")
            raise DatabaseException("bulk_create", str(e))
    
    def bulk_update(
        self,
        updates: List[Dict[str, Any]],
        tenant_id: Optional[uuid.UUID] = None,
        updated_by: Optional[uuid.UUID] = None
    ) -> int:
        """
        Update multiple records.
        
        Args:
            updates: List of update dictionaries with 'id' and update fields
            tenant_id: Tenant ID for validation
            updated_by: User ID who updated the records
            
        Returns:
            int: Number of records updated
        """
        updated_count = 0
        
        try:
            for update_data in updates:
                record_id = update_data.pop('id', None)
                if not record_id:
                    continue
                
                # Add metadata
                if updated_by and hasattr(self.model, 'updated_by'):
                    update_data['updated_by'] = updated_by
                
                if hasattr(self.model, 'updated_at'):
                    update_data['updated_at'] = datetime.utcnow()
                
                # Build update query
                query = self.db.query(self.model).filter(self.model.id == record_id)
                
                if tenant_id and hasattr(self.model, 'tenant_id'):
                    query = query.filter(self.model.tenant_id == tenant_id)
                
                # Execute update
                result = query.update(update_data)
                updated_count += result
            
            self.db.commit()
            self.logger.info(f"Bulk updated {updated_count} {self.model.__name__} records")
            return updated_count
        
        except SQLAlchemyError as e:
            self.db.rollback()
            self.logger.error(f"Error in bulk update for {self.model.__name__}: {e}")
            raise DatabaseException("bulk_update", str(e))
    
    # Statistics and Analytics
    def get_count_by_date(
        self,
        date_field: str = "created_at",
        days: int = 30,
        tenant_id: Optional[uuid.UUID] = None
    ) -> List[Dict[str, Any]]:
        """
        Get record counts grouped by date.
        
        Args:
            date_field: Field to group by
            days: Number of days to look back
            tenant_id: Tenant ID for filtering
            
        Returns:
            List[Dict[str, Any]]: Daily counts
        """
        try:
            start_date = datetime.utcnow() - timedelta(days=days)
            
            query = self.db.query(
                func.date(getattr(self.model, date_field)).label('date'),
                func.count(self.model.id).label('count')
            ).filter(
                getattr(self.model, date_field) >= start_date
            )
            
            if tenant_id and hasattr(self.model, 'tenant_id'):
                query = query.filter(self.model.tenant_id == tenant_id)
            
            if hasattr(self.model, 'is_active'):
                query = query.filter(self.model.is_active == True)
            
            results = query.group_by(func.date(getattr(self.model, date_field))).all()
            
            return [
                {
                    "date": result.date.isoformat(),
                    "count": result.count
                }
                for result in results
            ]
        
        except SQLAlchemyError as e:
            self.logger.error(f"Error getting date counts for {self.model.__name__}: {e}")
            raise DatabaseException("get_count_by_date", str(e))