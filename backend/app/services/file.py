"""File upload and management service with AWS S3 integration."""

import logging
import boto3
import mimetypes
import hashlib
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, BinaryIO
from botocore.exceptions import ClientError
from PIL import Image
import io
import uuid
import os

from app.config.settings import settings
from app.core.exceptions import ValidationException, BusinessLogicException
from .base import BaseService

logger = logging.getLogger(__name__)

class FileService(BaseService):
    """Service for file upload and management."""
    
    ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.webp'}
    ALLOWED_DOCUMENT_EXTENSIONS = {'.pdf', '.doc', '.docx', '.xls', '.xlsx', '.csv', '.txt'}
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
    MAX_IMAGE_SIZE = 5 * 1024 * 1024   # 5MB
    
    def __init__(self, db_session=None):
        super().__init__(db_session)
        
        # Initialize AWS S3 client
        if settings.AWS_REGION:
            self.s3_client = boto3.client(
                's3',
                region_name=settings.AWS_REGION
            )
        else:
            self.s3_client = None
            logger.warning("AWS S3 client not configured")
    
    def upload_file(
        self,
        file_data: BinaryIO,
        filename: str,
        folder: str = "uploads",
        organization_id: str = None,
        content_type: str = None,
        max_size: int = None,
        allowed_extensions: set = None
    ) -> Dict[str, Any]:
        """Upload file to S3 and return file info."""
        try:
            # Validate file
            file_info = self._validate_file(
                file_data, 
                filename, 
                max_size or self.MAX_FILE_SIZE,
                allowed_extensions
            )
            
            # Generate unique file key
            file_extension = os.path.splitext(filename)[1].lower()
            unique_filename = f"{uuid.uuid4()}{file_extension}"
            
            # Create S3 key with folder structure
            if organization_id:
                s3_key = f"{folder}/{organization_id}/{unique_filename}"
            else:
                s3_key = f"{folder}/{unique_filename}"
            
            # Determine content type
            if not content_type:
                content_type, _ = mimetypes.guess_type(filename)
                content_type = content_type or 'application/octet-stream'
            
            # Upload to S3
            file_url = self._upload_to_s3(
                file_data,
                s3_key,
                content_type,
                filename
            )
            
            # Process image if it's an image file
            image_metadata = None
            if self._is_image_file(filename):
                image_metadata = self._process_image(file_data, s3_key)
            
            return {
                'file_url': file_url,
                's3_key': s3_key,
                'original_filename': filename,
                'content_type': content_type,
                'file_size': file_info['size'],
                'file_hash': file_info['hash'],
                'image_metadata': image_metadata,
                'uploaded_at': datetime.utcnow()
            }
            
        except Exception as e:
            if isinstance(e, ValidationException):
                raise
            logger.error(f"File upload error: {e}")
            raise BusinessLogicException("File upload failed")
    
    def _validate_file(
        self,
        file_data: BinaryIO,
        filename: str,
        max_size: int,
        allowed_extensions: set = None
    ) -> Dict[str, Any]:
        """Validate uploaded file."""
        # Check file extension
        file_extension = os.path.splitext(filename)[1].lower()
        
        if allowed_extensions and file_extension not in allowed_extensions:
            raise ValidationException(f"File type {file_extension} not allowed")
        
        # Read file content
        file_content = file_data.read()
        file_size = len(file_content)
        
        # Reset file pointer
        file_data.seek(0)
        
        # Check file size
        if file_size > max_size:
            raise ValidationException(f"File size ({file_size} bytes) exceeds maximum allowed size ({max_size} bytes)")
        
        if file_size == 0:
            raise ValidationException("Empty file not allowed")
        
        # Generate file hash
        file_hash = hashlib.sha256(file_content).hexdigest()
        
        return {
            'size': file_size,
            'hash': file_hash,
            'extension': file_extension
        }
    
    def _upload_to_s3(
        self,
        file_data: BinaryIO,
        s3_key: str,
        content_type: str,
        original_filename: str
    ) -> str:
        """Upload file to S3 bucket."""
        if not self.s3_client:
            raise BusinessLogicException("S3 client not configured")
        
        try:
            # Upload file
            self.s3_client.upload_fileobj(
                file_data,
                settings.S3_BUCKET_NAME,
                s3_key,
                ExtraArgs={
                    'ContentType': content_type,
                    'Metadata': {
                        'original-filename': original_filename,
                        'uploaded-at': datetime.utcnow().isoformat()
                    }
                }
            )
            
            # Generate file URL
            if settings.CLOUDFRONT_DOMAIN:
                file_url = f"https://{settings.CLOUDFRONT_DOMAIN}/{s3_key}"
            else:
                file_url = f"https://{settings.S3_BUCKET_NAME}.s3.{settings.AWS_REGION}.amazonaws.com/{s3_key}"
            
            return file_url
            
        except ClientError as e:
            logger.error(f"S3 upload error: {e}")
            raise BusinessLogicException("Failed to upload file to S3")
    
    def _is_image_file(self, filename: str) -> bool:
        """Check if file is an image."""
        extension = os.path.splitext(filename)[1].lower()
        return extension in self.ALLOWED_IMAGE_EXTENSIONS
    
    def _process_image(self, file_data: BinaryIO, s3_key: str) -> Dict[str, Any]:
        """Process image file and create thumbnails."""
        try:
            file_data.seek(0)
            image = Image.open(file_data)
            
            metadata = {
                'width': image.width,
                'height': image.height,
                'format': image.format,
                'mode': image.mode
            }
            
            # Create thumbnail
            thumbnail_key = s3_key.replace('.', '_thumb.')
            thumbnail_url = self._create_thumbnail(image, thumbnail_key)
            if thumbnail_url:
                metadata['thumbnail_url'] = thumbnail_url
            
            return metadata
            
        except Exception as e:
            logger.warning(f"Image processing failed: {e}")
            return None
    
    def _create_thumbnail(self, image: Image.Image, thumbnail_key: str, size: tuple = (300, 300)) -> Optional[str]:
        """Create and upload image thumbnail."""
        try:
            # Create thumbnail
            image_copy = image.copy()
            image_copy.thumbnail(size, Image.Resampling.LANCZOS)
            
            # Save to bytes
            output = io.BytesIO()
            format = image.format or 'JPEG'
            image_copy.save(output, format=format, quality=85, optimize=True)
            output.seek(0)
            
            # Upload thumbnail
            content_type = f"image/{format.lower()}"
            self.s3_client.upload_fileobj(
                output,
                settings.S3_BUCKET_NAME,
                thumbnail_key,
                ExtraArgs={
                    'ContentType': content_type,
                    'Metadata': {
                        'type': 'thumbnail',
                        'original-size': f"{image.width}x{image.height}",
                        'thumbnail-size': f"{size[0]}x{size[1]}"
                    }
                }
            )
            
            # Generate thumbnail URL
            if settings.CLOUDFRONT_DOMAIN:
                return f"https://{settings.CLOUDFRONT_DOMAIN}/{thumbnail_key}"
            else:
                return f"https://{settings.S3_BUCKET_NAME}.s3.{settings.AWS_REGION}.amazonaws.com/{thumbnail_key}"
                
        except Exception as e:
            logger.error(f"Thumbnail creation failed: {e}")
            return None
    
    def upload_event_logo(
        self,
        file_data: BinaryIO,
        filename: str,
        event_id: str,
        organization_id: str
    ) -> Dict[str, Any]:
        """Upload event logo image."""
        return self.upload_file(
            file_data=file_data,
            filename=filename,
            folder=f"events/{event_id}/logos",
            organization_id=organization_id,
            max_size=self.MAX_IMAGE_SIZE,
            allowed_extensions=self.ALLOWED_IMAGE_EXTENSIONS
        )
    
    def upload_organization_logo(
        self,
        file_data: BinaryIO,
        filename: str,
        organization_id: str
    ) -> Dict[str, Any]:
        """Upload organization logo image."""
        return self.upload_file(
            file_data=file_data,
            filename=filename,
            folder=f"organizations/{organization_id}/logos",
            organization_id=organization_id,
            max_size=self.MAX_IMAGE_SIZE,
            allowed_extensions=self.ALLOWED_IMAGE_EXTENSIONS
        )
    
    def upload_attendee_import_file(
        self,
        file_data: BinaryIO,
        filename: str,
        event_id: str,
        organization_id: str
    ) -> Dict[str, Any]:
        """Upload attendee import file (CSV/Excel)."""
        allowed_extensions = {'.csv', '.xlsx', '.xls'}
        
        return self.upload_file(
            file_data=file_data,
            filename=filename,
            folder=f"events/{event_id}/imports",
            organization_id=organization_id,
            max_size=self.MAX_FILE_SIZE,
            allowed_extensions=allowed_extensions
        )
    
    def generate_presigned_url(
        self,
        s3_key: str,
        expiration: int = 3600,
        method: str = "get_object"
    ) -> str:
        """Generate presigned URL for S3 object."""
        if not self.s3_client:
            raise BusinessLogicException("S3 client not configured")
        
        try:
            url = self.s3_client.generate_presigned_url(
                method,
                Params={'Bucket': settings.S3_BUCKET_NAME, 'Key': s3_key},
                ExpiresIn=expiration
            )
            return url
            
        except ClientError as e:
            logger.error(f"Presigned URL generation error: {e}")
            raise BusinessLogicException("Failed to generate file URL")
    
    def delete_file(self, s3_key: str) -> bool:
        """Delete file from S3."""
        if not self.s3_client:
            return False
        
        try:
            self.s3_client.delete_object(
                Bucket=settings.S3_BUCKET_NAME,
                Key=s3_key
            )
            
            # Also delete thumbnail if exists
            if self._is_image_file(s3_key):
                thumbnail_key = s3_key.replace('.', '_thumb.')
                try:
                    self.s3_client.delete_object(
                        Bucket=settings.S3_BUCKET_NAME,
                        Key=thumbnail_key
                    )
                except:
                    pass  # Thumbnail might not exist
            
            logger.info(f"Deleted file: {s3_key}")
            return True
            
        except ClientError as e:
            logger.error(f"File deletion error: {e}")
            return False
    
    def get_file_info(self, s3_key: str) -> Dict[str, Any]:
        """Get file information from S3."""
        if not self.s3_client:
            return {}
        
        try:
            response = self.s3_client.head_object(
                Bucket=settings.S3_BUCKET_NAME,
                Key=s3_key
            )
            
            return {
                'content_length': response.get('ContentLength'),
                'content_type': response.get('ContentType'),
                'last_modified': response.get('LastModified'),
                'metadata': response.get('Metadata', {}),
                's3_key': s3_key
            }
            
        except ClientError as e:
            logger.error(f"Error getting file info: {e}")
            return {}
    
    def list_organization_files(
        self,
        organization_id: str,
        folder: str = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """List files for an organization."""
        if not self.s3_client:
            return []
        
        try:
            prefix = f"uploads/{organization_id}/"
            if folder:
                prefix += f"{folder}/"
            
            response = self.s3_client.list_objects_v2(
                Bucket=settings.S3_BUCKET_NAME,
                Prefix=prefix,
                MaxKeys=limit
            )
            
            files = []
            for obj in response.get('Contents', []):
                files.append({
                    's3_key': obj['Key'],
                    'size': obj['Size'],
                    'last_modified': obj['LastModified'],
                    'filename': os.path.basename(obj['Key'])
                })
            
            return files
            
        except ClientError as e:
            logger.error(f"Error listing files: {e}")
            return []
    
    def cleanup_old_files(self, days_old: int = 30) -> Dict[str, Any]:
        """Clean up old temporary files."""
        if not self.s3_client:
            return {'deleted': 0, 'errors': 0}
        
        results = {'deleted': 0, 'errors': 0}
        
        try:
            # Calculate cutoff date
            cutoff_date = datetime.utcnow() - timedelta(days=days_old)
            
            # List objects in temp folder
            response = self.s3_client.list_objects_v2(
                Bucket=settings.S3_BUCKET_NAME,
                Prefix='temp/'
            )
            
            for obj in response.get('Contents', []):
                if obj['LastModified'].replace(tzinfo=None) < cutoff_date:
                    try:
                        self.delete_file(obj['Key'])
                        results['deleted'] += 1
                    except Exception as e:
                        logger.error(f"Error deleting old file {obj['Key']}: {e}")
                        results['errors'] += 1
            
            return results
            
        except Exception as e:
            logger.error(f"Cleanup error: {e}")
            return results