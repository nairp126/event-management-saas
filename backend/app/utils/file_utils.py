"""File handling utility functions."""

import logging
import os
import mimetypes
import hashlib
import uuid
from typing import Dict, List, Any, Optional, BinaryIO
import csv
import pandas as pd
from datetime import datetime
import json
import zipfile
import tempfile
import io
logger = logging.getLogger(__name__)

class FileUtils:
    """Utility class for file handling operations."""
    
    # Supported file formats
    SUPPORTED_IMAGE_FORMATS = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'}
    SUPPORTED_DOCUMENT_FORMATS = {'.pdf', '.doc', '.docx', '.txt', '.rtf'}
    SUPPORTED_SPREADSHEET_FORMATS = {'.csv', '.xlsx', '.xls'}
    SUPPORTED_ARCHIVE_FORMATS = {'.zip', '.tar', '.gz'}
    
    @staticmethod
    def get_file_extension(filename: str) -> str:
        """Get file extension in lowercase."""
        return os.path.splitext(filename)[1].lower()
    
    @staticmethod
    def get_file_info(file_path: str) -> Dict[str, Any]:
        """Get comprehensive file information."""
        try:
            if not os.path.exists(file_path):
                return {'error': 'File not found'}
            
            stat_info = os.stat(file_path)
            
            return {
                'filename': os.path.basename(file_path),
                'extension': FileUtils.get_file_extension(file_path),
                'size_bytes': stat_info.st_size,
                'size_human': FileUtils.format_file_size(stat_info.st_size),
                'created_at': datetime.fromtimestamp(stat_info.st_ctime),
                'modified_at': datetime.fromtimestamp(stat_info.st_mtime),
                'mime_type': mimetypes.guess_type(file_path)[0],
                'is_image': FileUtils.is_image_file(file_path),
                'is_document': FileUtils.is_document_file(file_path),
                'is_spreadsheet': FileUtils.is_spreadsheet_file(file_path)
            }
            
        except Exception as e:
            logger.error(f"Error getting file info: {e}")
            return {'error': str(e)}
    
    @staticmethod
    def format_file_size(size_bytes: int) -> str:
        """Format file size in human readable format."""
        if size_bytes == 0:
            return "0B"
        
        size_names = ["B", "KB", "MB", "GB", "TB"]
        size_index = 0
        size_value = float(size_bytes)
        
        while size_value >= 1024 and size_index < len(size_names) - 1:
            size_value /= 1024
            size_index += 1
        
        return f"{size_value:.1f}{size_names[size_index]}"
    
    @staticmethod
    def generate_unique_filename(original_filename: str, preserve_extension: bool = True) -> str:
        """Generate unique filename with UUID prefix."""
        if preserve_extension:
            name, ext = os.path.splitext(original_filename)
            return f"{uuid.uuid4()}_{name}{ext}"
        else:
            return str(uuid.uuid4())
    
    @staticmethod
    def sanitize_filename(filename: str) -> str:
        """Sanitize filename for safe storage."""
        # Remove/replace dangerous characters
        dangerous_chars = '<>:"/\\|?*'
        for char in dangerous_chars:
            filename = filename.replace(char, '_')
        
        # Remove leading/trailing spaces and dots
        filename = filename.strip(' .')
        
        # Ensure filename is not empty
        if not filename:
            filename = 'unnamed_file'
        
        # Limit length
        if len(filename) > 255:
            name, ext = os.path.splitext(filename)
            filename = name[:255-len(ext)] + ext
        
        return filename
    
    @staticmethod
    def calculate_file_hash(file_data: BinaryIO, algorithm: str = 'sha256') -> str:
        """Calculate hash of file content."""
        try:
            hash_obj = hashlib.new(algorithm)
            
            # Reset file pointer
            file_data.seek(0)
            
            # Read file in chunks
            while chunk := file_data.read(8192):
                hash_obj.update(chunk)
            
            # Reset file pointer
            file_data.seek(0)
            
            return hash_obj.hexdigest()
            
        except Exception as e:
            logger.error(f"Error calculating file hash: {e}")
            raise
    
    @staticmethod
    def is_image_file(filename: str) -> bool:
        """Check if file is an image."""
        extension = FileUtils.get_file_extension(filename)
        return extension in FileUtils.SUPPORTED_IMAGE_FORMATS
    
    @staticmethod
    def is_document_file(filename: str) -> bool:
        """Check if file is a document."""
        extension = FileUtils.get_file_extension(filename)
        return extension in FileUtils.SUPPORTED_DOCUMENT_FORMATS
    
    @staticmethod
    def is_spreadsheet_file(filename: str) -> bool:
        """Check if file is a spreadsheet."""
        extension = FileUtils.get_file_extension(filename)
        return extension in FileUtils.SUPPORTED_SPREADSHEET_FORMATS
    
    @staticmethod
    def is_archive_file(filename: str) -> bool:
        """Check if file is an archive."""
        extension = FileUtils.get_file_extension(filename)
        return extension in FileUtils.SUPPORTED_ARCHIVE_FORMATS
    
    @staticmethod
    def validate_file_type(filename: str, allowed_types: set) -> bool:
        """Validate file type against allowed types."""
        extension = FileUtils.get_file_extension(filename)
        return extension in allowed_types
    
    @staticmethod
    def read_csv_file(file_data: BinaryIO, encoding: str = 'utf-8') -> List[Dict[str, Any]]:
        """Read CSV file and return list of dictionaries."""
        try:
            file_data.seek(0)
            content = file_data.read().decode(encoding)
            file_data.seek(0)
            
            # Parse CSV
            csv_reader = csv.DictReader(content.splitlines())
            rows = []
            
            for row in csv_reader:
                # Clean up keys (remove extra whitespace)
                clean_row = {key.strip(): value.strip() if value else '' for key, value in row.items()}
                rows.append(clean_row)
            
            return rows
            
        except Exception as e:
            logger.error(f"Error reading CSV file: {e}")
            raise
    
    @staticmethod
    def read_excel_file(file_data: BinaryIO, sheet_name: Optional[str] = None) -> List[Dict[str, Any]]:
        """Read Excel file and return list of dictionaries."""
        try:
            file_data.seek(0)
            
            # Read Excel file
            if sheet_name:
                df = pd.read_excel(file_data, sheet_name=sheet_name)
            else:
                df = pd.read_excel(file_data)
            
            # Convert to list of dictionaries
            rows = df.fillna('').to_dict('records')
            
            # Clean up data
            clean_rows = []
            for row in rows:
                clean_row = {}
                for key, value in row.items():
                    # Clean up column names
                    clean_key = str(key).strip()
                    # Convert values to strings and clean up
                    clean_value = str(value).strip() if pd.notna(value) else ''
                    clean_row[clean_key] = clean_value
                clean_rows.append(clean_row)
            
            return clean_rows
            
        except Exception as e:
            logger.error(f"Error reading Excel file: {e}")
            raise
    
    @staticmethod
    def parse_attendee_import_file(file_data: BinaryIO, filename: str) -> Dict[str, Any]:
        """Parse attendee import file (CSV or Excel) and validate data."""
        try:
            extension = FileUtils.get_file_extension(filename)
            
            # Read file based on extension
            if extension == '.csv':
                raw_data = FileUtils.read_csv_file(file_data)
            elif extension in ['.xlsx', '.xls']:
                raw_data = FileUtils.read_excel_file(file_data)
            else:
                raise ValueError(f"Unsupported file format: {extension}")
            
            # Validate and parse attendee data
            parsed_data = []
            errors = []
            
            # Expected columns (case-insensitive mapping)
            column_mapping = {
                'first_name': ['first name', 'firstname', 'first', 'given name'],
                'last_name': ['last name', 'lastname', 'last', 'surname', 'family name'],
                'email': ['email', 'email address', 'e-mail'],
                'phone': ['phone', 'phone number', 'mobile', 'cell'],
                'organization': ['organization', 'company', 'org'],
                'job_title': ['job title', 'title', 'position', 'role'],
                'dietary_requirements': ['dietary requirements', 'dietary', 'diet', 'allergies'],
                'accessibility_requirements': ['accessibility', 'accessibility requirements', 'special needs'],
                'ticket_type': ['ticket type', 'ticket', 'type'],
                'registration_status': ['status', 'registration status']
            }
            
            # Find actual column names in file
            if raw_data:
                file_columns = list(raw_data[0].keys())
                mapped_columns = FileUtils._map_columns(file_columns, column_mapping)
                
                for row_index, row in enumerate(raw_data):
                    try:
                        attendee_data = FileUtils._parse_attendee_row(row, mapped_columns, row_index + 1)
                        if attendee_data:
                            parsed_data.append(attendee_data)
                    except Exception as e:
                        errors.append(f"Row {row_index + 1}: {str(e)}")
            
            return {
                'success': True,
                'total_rows': len(raw_data),
                'valid_rows': len(parsed_data),
                'invalid_rows': len(errors),
                'data': parsed_data,
                'errors': errors,
                'column_mapping': mapped_columns
            }
            
        except Exception as e:
            logger.error(f"Error parsing attendee import file: {e}")
            return {
                'success': False,
                'error': str(e),
                'data': [],
                'errors': []
            }
    
    @staticmethod
    def _map_columns(file_columns: List[str], column_mapping: Dict[str, List[str]]) -> Dict[str, str]:
        """Map file columns to standard field names."""
        mapped = {}
        
        for standard_field, possible_names in column_mapping.items():
            for file_col in file_columns:
                file_col_lower = file_col.lower().strip()
                if file_col_lower in [name.lower() for name in possible_names]:
                    mapped[standard_field] = file_col
                    break
        
        return mapped
    
    @staticmethod
    def _parse_attendee_row(row: Dict[str, Any], column_mapping: Dict[str, str], row_number: int) -> Dict[str, Any]:
        """Parse a single attendee row from import file."""
        attendee_data = {}
        
        # Required fields
        first_name = row.get(column_mapping.get('first_name', ''), '').strip()
        last_name = row.get(column_mapping.get('last_name', ''), '').strip()
        email = row.get(column_mapping.get('email', ''), '').strip()
        
        if not first_name:
            raise ValueError("First name is required")
        if not email:
            raise ValueError("Email is required")
        
        # Basic email validation
        if '@' not in email or '.' not in email:
            raise ValueError(f"Invalid email format: {email}")
        
        # Build attendee data
        attendee_data = {
            'first_name': first_name,
            'last_name': last_name,
            'email': email.lower(),
            'phone': row.get(column_mapping.get('phone', ''), '').strip(),
            'organization': row.get(column_mapping.get('organization', ''), '').strip(),
            'job_title': row.get(column_mapping.get('job_title', ''), '').strip(),
            'dietary_requirements': row.get(column_mapping.get('dietary_requirements', ''), '').strip(),
            'accessibility_requirements': row.get(column_mapping.get('accessibility_requirements', ''), '').strip(),
            'ticket_type': row.get(column_mapping.get('ticket_type', ''), 'general').strip().lower(),
            'registration_status': row.get(column_mapping.get('registration_status', ''), 'confirmed').strip().lower()
        }
        
        # Validate ticket type
        valid_ticket_types = ['general', 'vip', 'speaker', 'staff', 'press']
        if attendee_data['ticket_type'] not in valid_ticket_types:
            attendee_data['ticket_type'] = 'general'
        
        # Validate registration status
        valid_statuses = ['pending', 'confirmed', 'approved', 'waitlisted', 'cancelled']
        if attendee_data['registration_status'] not in valid_statuses:
            attendee_data['registration_status'] = 'confirmed'
        
        return attendee_data
    
    @staticmethod
    def create_zip_archive(files_data: List[Dict[str, Any]], archive_name: str = None) -> bytes:
        """Create ZIP archive from list of files."""
        try:
            if not archive_name:
                archive_name = f"archive_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
            
            # Create zip in memory
            zip_buffer = io.BytesIO()
            
            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                for file_info in files_data:
                    filename = file_info.get('filename', 'unnamed_file')
                    content = file_info.get('content', b'')
                    
                    if isinstance(content, str):
                        content = content.encode('utf-8')
                    
                    zip_file.writestr(filename, content)
            
            return zip_buffer.getvalue()
            
        except Exception as e:
            logger.error(f"Error creating ZIP archive: {e}")
            raise
    
    @staticmethod
    def extract_zip_archive(zip_data: BinaryIO, extract_path: str = None) -> List[Dict[str, Any]]:
        """Extract ZIP archive and return file information."""
        try:
            extracted_files = []
            
            with zipfile.ZipFile(zip_data, 'r') as zip_file:
                for file_info in zip_file.filelist:
                    if not file_info.is_dir():
                        file_content = zip_file.read(file_info.filename)
                        
                        extracted_files.append({
                            'filename': file_info.filename,
                            'size': file_info.file_size,
                            'compressed_size': file_info.compress_size,
                            'content': file_content,
                            'date_time': datetime(*file_info.date_time)
                        })
                        
                        # Save to disk if extract_path provided
                        if extract_path:
                            try:
                                # Sanitize filename to prevent path traversal
                                safe_filename = FileUtils.sanitize_filename(os.path.basename(file_info.filename))
                                if not safe_filename:
                                    logger.warning(f"Skipping invalid filename: {file_info.filename}")
                                    continue
                                
                                file_path = os.path.join(extract_path, safe_filename)
                                
                                # Ensure path is within extract directory
                                if not os.path.abspath(file_path).startswith(os.path.abspath(extract_path)):
                                    logger.warning(f"Path traversal attempt blocked: {file_info.filename}")
                                    continue
                                
                                # Create directory and write file
                                os.makedirs(os.path.dirname(file_path), exist_ok=True)
                                with open(file_path, 'wb') as f:
                                    f.write(file_content)
                                    
                            except (OSError, IOError) as e:
                                logger.error(f"Failed to extract file {file_info.filename}: {e}")
                                continue
                            except Exception as e:
                                logger.error(f"Unexpected error extracting {file_info.filename}: {e}")
                                continue
            
            return extracted_files
            
        except zipfile.BadZipFile as e:
            logger.error(f"Invalid ZIP file: {e}")
            raise ValueError(f"Invalid ZIP file: {e}")
        except Exception as e:
            logger.error(f"Error extracting ZIP archive: {e}")
            raise
    
    @staticmethod
    def convert_to_csv(data: List[Dict[str, Any]], filename: str = None) -> str:
        """Convert list of dictionaries to CSV string."""
        try:
            if not data:
                return ""
            
            # Get all unique keys for header
            all_keys = set()
            for row in data:
                all_keys.update(row.keys())
            
            # Create CSV content
            output = io.StringIO()
            writer = csv.DictWriter(output, fieldnames=sorted(all_keys))
            
            writer.writeheader()
            for row in data:
                writer.writerow(row)
            
            return output.getvalue()
            
        except Exception as e:
            logger.error(f"Error converting to CSV: {e}")
            raise
    
    @staticmethod
    def backup_file(file_path: str, backup_dir: str = None) -> str:
        """Create backup of file with timestamp."""
        try:
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"File not found: {file_path}")
            
            # Determine backup directory
            if not backup_dir:
                backup_dir = os.path.join(os.path.dirname(file_path), 'backups')
            
            os.makedirs(backup_dir, exist_ok=True)
            
            # Create backup filename with timestamp
            filename = os.path.basename(file_path)
            name, ext = os.path.splitext(filename)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_filename = f"{name}_backup_{timestamp}{ext}"
            backup_path = os.path.join(backup_dir, backup_filename)
            
            # Copy file
            import shutil
            shutil.copy2(file_path, backup_path)
            
            return backup_path
            
        except Exception as e:
            logger.error(f"Error backing up file: {e}")
            raise
    
    @staticmethod
    def clean_temp_files(temp_dir: str = None, max_age_hours: int = 24) -> int:
        """Clean temporary files older than specified age."""
        try:
            if not temp_dir:
                temp_dir = tempfile.gettempdir()
            
            if not os.path.exists(temp_dir):
                return 0
            
            cutoff_time = datetime.now().timestamp() - (max_age_hours * 3600)
            cleaned_count = 0
            
            for filename in os.listdir(temp_dir):
                file_path = os.path.join(temp_dir, filename)
                
                if os.path.isfile(file_path):
                    file_mtime = os.path.getmtime(file_path)
                    
                    if file_mtime < cutoff_time:
                        try:
                            os.remove(file_path)
                            cleaned_count += 1
                        except Exception as e:
                            logger.warning(f"Could not delete temp file {file_path}: {e}")
            
            return cleaned_count
            
        except Exception as e:
            logger.error(f"Error cleaning temp files: {e}")
            return 0
                