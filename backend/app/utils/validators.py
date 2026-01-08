"""Custom validators for data validation and sanitization."""

import re
import logging
from typing import Optional, List, Dict, Any, Union
from datetime import datetime, date, time, timedelta
from urllib.parse import urlparse
import phonenumbers
from email_validator import validate_email, EmailNotValidError
import unicodedata
import json
from decimal import Decimal, InvalidOperation

logger = logging.getLogger(__name__)

class CustomValidators:
    """Custom validation utilities for the application."""
    
    # Regular expressions for common validations
    SLUG_REGEX = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
    USERNAME_REGEX = re.compile(r'^[a-zA-Z0-9_]{3,30}$')
    PASSWORD_REGEX = re.compile(r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]{8,}$')
    HEX_COLOR_REGEX = re.compile(r'^#(?:[0-9a-fA-F]{3}){1,2}$')
    UUID_REGEX = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')
    DOMAIN_REGEX = re.compile(r'^[a-zA-Z0-9]([a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?(\.[a-zA-Z0-9]([a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?)*$')
    
    @staticmethod
    def validate_email_address(email: str) -> Dict[str, Any]:
        """
        Validate email address format and domain.
        
        Args:
            email: Email address to validate
            
        Returns:
            Dictionary with validation result and details
        """
        try:
            if not email or not isinstance(email, str):
                return {
                    'valid': False,
                    'error': 'Email address is required',
                    'normalized': None
                }
            
            # Use email-validator library for comprehensive validation
            validation_result = validate_email(
                email,
                check_deliverability=True  # Check if domain exists
            )
            
            return {
                'valid': True,
                'normalized': validation_result.email,
                'local': validation_result.local,
                'domain': validation_result.domain,
                'ascii_email': validation_result.ascii_email,
                'smtputf8': validation_result.smtputf8
            }
            
        except EmailNotValidError as e:
            return {
                'valid': False,
                'error': str(e),
                'normalized': None
            }
        except Exception as e:
            logger.error(f"Email validation error: {e}")
            return {
                'valid': False,
                'error': 'Email validation failed',
                'normalized': None
            }
    
    @staticmethod
    def validate_phone_number(phone: str, country_code: str = 'US') -> Dict[str, Any]:
        """
        Validate and format phone number.
        
        Args:
            phone: Phone number to validate
            country_code: Country code for validation (default: US)
            
        Returns:
            Dictionary with validation result and formatted number
        """
        try:
            if not phone or not isinstance(phone, str):
                return {
                    'valid': False,
                    'error': 'Phone number is required',
                    'formatted': None
                }
            
            # Parse phone number
            parsed_number = phonenumbers.parse(phone, country_code)
            
            # Check if number is valid
            if not phonenumbers.is_valid_number(parsed_number):
                return {
                    'valid': False,
                    'error': 'Invalid phone number',
                    'formatted': None
                }
            
            # Format number in different formats
            return {
                'valid': True,
                'formatted': {
                    'international': phonenumbers.format_number(parsed_number, phonenumbers.PhoneNumberFormat.INTERNATIONAL),
                    'national': phonenumbers.format_number(parsed_number, phonenumbers.PhoneNumberFormat.NATIONAL),
                    'e164': phonenumbers.format_number(parsed_number, phonenumbers.PhoneNumberFormat.E164)
                },
                'country_code': parsed_number.country_code,
                'national_number': parsed_number.national_number,
                'number_type': phonenumbers.number_type(parsed_number)
            }
            
        except phonenumbers.NumberParseException as e:
            return {
                'valid': False,
                'error': f'Phone number parsing error: {e}',
                'formatted': None
            }
        except Exception as e:
            logger.error(f"Phone validation error: {e}")
            return {
                'valid': False,
                'error': 'Phone number validation failed',
                'formatted': None
            }
    
    @staticmethod
    def validate_password_strength(password: str) -> Dict[str, Any]:
        """
        Validate password strength and security.
        
        Args:
            password: Password to validate
            
        Returns:
            Dictionary with validation result and strength score
        """
        if not password or not isinstance(password, str):
            return {
                'valid': False,
                'error': 'Password is required',
                'score': 0,
                'suggestions': []
            }
        
        score = 0
        suggestions = []
        
        # Length check
        if len(password) >= 8:
            score += 1
        else:
            suggestions.append('Use at least 8 characters')
        
        if len(password) >= 12:
            score += 1
        else:
            suggestions.append('Consider using 12+ characters for better security')
        
        # Character variety checks
        if re.search(r'[a-z]', password):
            score += 1
        else:
            suggestions.append('Include lowercase letters')
        
        if re.search(r'[A-Z]', password):
            score += 1
        else:
            suggestions.append('Include uppercase letters')
        
        if re.search(r'\d', password):
            score += 1
        else:
            suggestions.append('Include numbers')
        
        if re.search(r'[@$!%*?&]', password):
            score += 1
        else:
            suggestions.append('Include special characters (@$!%*?&)')
        
        # Common password checks
        common_passwords = ['password', '123456', 'qwerty', 'abc123', 'password123']
        if password.lower() in common_passwords:
            score = max(0, score - 2)
            suggestions.append('Avoid common passwords')
        
        # Sequential characters check
        if re.search(r'123|abc|qwe', password.lower()):
            score = max(0, score - 1)
            suggestions.append('Avoid sequential characters')
        
        # Determine strength level
        if score >= 5:
            strength = 'Strong'
            valid = True
        elif score >= 3:
            strength = 'Medium'
            valid = True
        else:
            strength = 'Weak'
            valid = False
        
        return {
            'valid': valid,
            'score': score,
            'strength': strength,
            'suggestions': suggestions
        }
    
    @staticmethod
    def validate_url(url: str) -> Dict[str, Any]:
        """
        Validate URL format and accessibility.
        
        Args:
            url: URL to validate
            
        Returns:
            Dictionary with validation result and parsed components
        """
        try:
            if not url or not isinstance(url, str):
                return {
                    'valid': False,
                    'error': 'URL is required',
                    'components': None
                }
            
            # Parse URL
            parsed = urlparse(url)
            
            # Check if URL has required components
            if not parsed.scheme or not parsed.netloc:
                return {
                    'valid': False,
                    'error': 'Invalid URL format',
                    'components': None
                }
            
            # Check allowed schemes
            allowed_schemes = ['http', 'https', 'ftp', 'ftps']
            if parsed.scheme.lower() not in allowed_schemes:
                return {
                    'valid': False,
                    'error': f'URL scheme not allowed: {parsed.scheme}',
                    'components': None
                }
            
            return {
                'valid': True,
                'components': {
                    'scheme': parsed.scheme,
                    'netloc': parsed.netloc,
                    'path': parsed.path,
                    'params': parsed.params,
                    'query': parsed.query,
                    'fragment': parsed.fragment
                },
                'normalized': url.lower()
            }
            
        except Exception as e:
            logger.error(f"URL validation error: {e}")
            return {
                'valid': False,
                'error': 'URL validation failed',
                'components': None
            }
    
    @staticmethod
    def validate_slug(slug: str) -> Dict[str, Any]:
        """
        Validate URL-friendly slug format.
        
        Args:
            slug: Slug to validate
            
        Returns:
            Dictionary with validation result
        """
        if not slug or not isinstance(slug, str):
            return {
                'valid': False,
                'error': 'Slug is required'
            }
        
        if len(slug) < 2:
            return {
                'valid': False,
                'error': 'Slug must be at least 2 characters long'
            }
        
        if len(slug) > 100:
            return {
                'valid': False,
                'error': 'Slug cannot exceed 100 characters'
            }
        
        if not CustomValidators.SLUG_REGEX.match(slug):
            return {
                'valid': False,
                'error': 'Slug can only contain lowercase letters, numbers, and hyphens'
            }
        
        if slug.startswith('-') or slug.endswith('-'):
            return {
                'valid': False,
                'error': 'Slug cannot start or end with a hyphen'
            }
        
        return {'valid': True}
    
    @staticmethod
    def validate_uuid(uuid_string: str) -> Dict[str, Any]:
        """
        Validate UUID format.
        
        Args:
            uuid_string: UUID string to validate
            
        Returns:
            Dictionary with validation result
        """
        if not uuid_string or not isinstance(uuid_string, str):
            return {
                'valid': False,
                'error': 'UUID is required'
            }
        
        if not CustomValidators.UUID_REGEX.match(uuid_string.lower()):
            return {
                'valid': False,
                'error': 'Invalid UUID format'
            }
        
        return {
            'valid': True,
            'normalized': uuid_string.lower()
        }
    
    @staticmethod
    def validate_date_range(start_date: Union[datetime, date, str], 
                          end_date: Union[datetime, date, str]) -> Dict[str, Any]:
        """
        Validate date range.
        
        Args:
            start_date: Start date
            end_date: End date
            
        Returns:
            Dictionary with validation result
        """
        try:
            # Convert strings to datetime objects if needed
            if isinstance(start_date, str):
                start_date = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
            elif isinstance(start_date, date) and not isinstance(start_date, datetime):
                start_date = datetime.combine(start_date, time.min)
            
            if isinstance(end_date, str):
                end_date = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
            elif isinstance(end_date, date) and not isinstance(end_date, datetime):
                end_date = datetime.combine(end_date, time.min)
            
            # Validate that end_date is after start_date
            if end_date <= start_date:
                return {
                    'valid': False,
                    'error': 'End date must be after start date'
                }
            
            # Check if date range is reasonable (not too far in future or past)
            now = datetime.now()
            if start_date > now + timedelta(days=365 * 5):  # 5 years in future
                return {
                    'valid': False,
                    'error': 'Start date cannot be more than 5 years in the future'
                }
            
            if end_date < now - timedelta(days=365 * 10):  # 10 years in past
                return {
                    'valid': False,
                    'error': 'End date cannot be more than 10 years in the past'
                }
            
            # Check if range is too long
            date_diff = end_date - start_date
            if date_diff.days > 365 * 2:  # 2 years
                return {
                    'valid': False,
                    'error': 'Date range cannot exceed 2 years'
                }
            
            return {
                'valid': True,
                'start_date': start_date,
                'end_date': end_date,
                'duration_days': date_diff.days,
                'duration_hours': int(date_diff.total_seconds() / 3600)
            }
            
        except ValueError as e:
            return {
                'valid': False,
                'error': f'Invalid date format: {e}'
            }
        except Exception as e:
            logger.error(f"Date range validation error: {e}")
            return {
                'valid': False,
                'error': 'Date range validation failed'
            }
    
    @staticmethod
    def validate_hex_color(color: str) -> Dict[str, Any]:
        """
        Validate hex color format.
        
        Args:
            color: Hex color string to validate
            
        Returns:
            Dictionary with validation result
        """
        if not color or not isinstance(color, str):
            return {
                'valid': False,
                'error': 'Color is required'
            }
        
        if not CustomValidators.HEX_COLOR_REGEX.match(color):
            return {
                'valid': False,
                'error': 'Invalid hex color format (use #RGB or #RRGGBB)'
            }
        
        # Normalize to 6-character format
        if len(color) == 4:  # #RGB
            normalized = f"#{color[1]}{color[1]}{color[2]}{color[2]}{color[3]}{color[3]}"
        else:
            normalized = color.upper()
        
        return {
            'valid': True,
            'normalized': normalized,
            'rgb': {
                'r': int(normalized[1:3], 16),
                'g': int(normalized[3:5], 16),
                'b': int(normalized[5:7], 16)
            }
        }
    
    @staticmethod
    def validate_username(username: str) -> Dict[str, Any]:
        """
        Validate username format.
        
        Args:
            username: Username to validate
            
        Returns:
            Dictionary with validation result
        """
        if not username or not isinstance(username, str):
            return {
                'valid': False,
                'error': 'Username is required'
            }
        
        if not CustomValidators.USERNAME_REGEX.match(username):
            return {
                'valid': False,
                'error': 'Username can only contain letters, numbers, and underscores (3-30 characters)'
            }
        
        # Check for reserved usernames
        reserved_usernames = [
            'admin', 'administrator', 'root', 'system', 'api', 'www', 'mail',
            'ftp', 'test', 'guest', 'anonymous', 'null', 'undefined'
        ]
        
        if username.lower() in reserved_usernames:
            return {
                'valid': False,
                'error': 'Username is reserved and cannot be used'
            }
        
        return {'valid': True}
    
    @staticmethod
    def validate_currency_amount(amount: Union[str, float, Decimal], 
                                currency_code: str = 'USD') -> Dict[str, Any]:
        """
        Validate currency amount.
        
        Args:
            amount: Amount to validate
            currency_code: Currency code (ISO 4217)
            
        Returns:
            Dictionary with validation result
        """
        try:
            if amount is None:
                return {
                    'valid': False,
                    'error': 'Amount is required'
                }
            
            # Convert to Decimal for precise calculation
            if isinstance(amount, str):
                decimal_amount = Decimal(amount)
            else:
                decimal_amount = Decimal(str(amount))
            
            # Check if amount is negative
            if decimal_amount < 0:
                return {
                    'valid': False,
                    'error': 'Amount cannot be negative'
                }
            
            # Check maximum amount (adjust based on requirements)
            max_amount = Decimal('1000000.00')  # 1 million
            if decimal_amount > max_amount:
                return {
                    'valid': False,
                    'error': f'Amount cannot exceed {max_amount}'
                }
            
            # Check decimal places (most currencies use 2)
            decimal_places = abs(decimal_amount.as_tuple().exponent)
            if decimal_places > 2:
                return {
                    'valid': False,
                    'error': 'Amount cannot have more than 2 decimal places'
                }
            
            return {
                'valid': True,
                'amount': decimal_amount,
                'formatted': f"{decimal_amount:.2f}",
                'currency': currency_code.upper()
            }
            
        except (ValueError, InvalidOperation) as e:
            return {
                'valid': False,
                'error': f'Invalid amount format: {e}'
            }
    
    @staticmethod
    def validate_json_data(json_string: str, max_size: int = 10240) -> Dict[str, Any]:
        """
        Validate JSON data format and size.
        
        Args:
            json_string: JSON string to validate
            max_size: Maximum size in bytes (default: 10KB)
            
        Returns:
            Dictionary with validation result
        """
        if not json_string or not isinstance(json_string, str):
            return {
                'valid': False,
                'error': 'JSON data is required'
            }
        
        # Check size limit
        if len(json_string.encode('utf-8')) > max_size:
            return {
                'valid': False,
                'error': f'JSON data exceeds maximum size of {max_size} bytes'
            }
        
        try:
            parsed_data = json.loads(json_string)
            
            return {
                'valid': True,
                'data': parsed_data,
                'size_bytes': len(json_string.encode('utf-8'))
            }
            
        except json.JSONDecodeError as e:
            return {
                'valid': False,
                'error': f'Invalid JSON format: {e}'
            }
    
    @staticmethod
    def validate_text_content(text: str, 
                            min_length: int = 0, 
                            max_length: int = 1000,
                            allow_html: bool = False) -> Dict[str, Any]:
        """
        Validate text content with length and format checks.
        
        Args:
            text: Text to validate
            min_length: Minimum length required
            max_length: Maximum length allowed
            allow_html: Whether HTML tags are allowed
            
        Returns:
            Dictionary with validation result
        """
        if text is None:
            text = ""
        
        if not isinstance(text, str):
            return {
                'valid': False,
                'error': 'Text must be a string'
            }
        
        # Length checks
        if len(text) < min_length:
            return {
                'valid': False,
                'error': f'Text must be at least {min_length} characters long'
            }
        
        if len(text) > max_length:
            return {
                'valid': False,
                'error': f'Text cannot exceed {max_length} characters'
            }
        
        # HTML check
        if not allow_html and re.search(r'<[^>]+>', text):
            return {
                'valid': False,
                'error': 'HTML tags are not allowed'
            }
        
        # Check for potentially harmful content
        suspicious_patterns = [
            r'<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>',  # Script tags
            r'javascript:',  # JavaScript URLs
            r'on\w+\s*=',  # Event handlers
        ]
        
        for pattern in suspicious_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return {
                    'valid': False,
                    'error': 'Potentially harmful content detected'
                }
        
        # Clean and normalize text
        cleaned_text = text.strip()
        
        return {
            'valid': True,
            'cleaned': cleaned_text,
            'length': len(cleaned_text),
            'word_count': len(cleaned_text.split()) if cleaned_text else 0
        }
    
    @staticmethod
    def sanitize_filename(filename: str) -> Dict[str, Any]:
        """
        Sanitize filename for safe storage.
        
        Args:
            filename: Original filename
            
        Returns:
            Dictionary with sanitized filename
        """
        if not filename or not isinstance(filename, str):
            return {
                'valid': False,
                'error': 'Filename is required',
                'sanitized': None
            }
        
        # Remove or replace dangerous characters
        # Keep only alphanumeric, dots, hyphens, and underscores
        sanitized = re.sub(r'[^\w\.-]', '_', filename)
        
        # Remove multiple consecutive dots or underscores
        sanitized = re.sub(r'[_.]{2,}', '_', sanitized)
        
        # Ensure filename doesn't start with a dot
        sanitized = sanitized.lstrip('.')
        
        # Limit filename length
        if len(sanitized) > 255:
            if '.' in sanitized:
                name_part, ext_part = sanitized.rsplit('.', 1)
                max_name_length = 255 - len(ext_part) - 1
                sanitized = f"{name_part[:max_name_length]}.{ext_part}"
            else:
                sanitized = sanitized[:255]
        
        # Check for reserved names (Windows)
        reserved_names = [
            'CON', 'PRN', 'AUX', 'NUL', 'COM1', 'COM2', 'COM3', 'COM4', 'COM5',
            'COM6', 'COM7', 'COM8', 'COM9', 'LPT1', 'LPT2', 'LPT3', 'LPT4',
            'LPT5', 'LPT6', 'LPT7', 'LPT8', 'LPT9'
        ]
        
        name_without_ext = sanitized.split('.')[0].upper()
        if name_without_ext in reserved_names:
            sanitized = f"file_{sanitized}"
        
        return {
            'valid': True,
            'sanitized': sanitized,
            'original': filename
        }
    
    @staticmethod
    def validate_timezone(timezone_str: str) -> Dict[str, Any]:
        """
        Validate timezone string.
        
        Args:
            timezone_str: Timezone string to validate
            
        Returns:
            Dictionary with validation result
        """
        if not timezone_str or not isinstance(timezone_str, str):
            return {
                'valid': False,
                'error': 'Timezone is required'
            }
        
        # Try zoneinfo first (Python 3.9+)
        try:
            from zoneinfo import ZoneInfo
            ZoneInfo(timezone_str)
            return {
                'valid': True,
                'timezone': timezone_str
            }
        except ImportError:
            pass  # Fall through to pytz
        except Exception:
            return {
                'valid': False,
                'error': f'Invalid timezone: {timezone_str}'
            }
        
        # Try pytz as fallback
        try:
            import pytz
            pytz.timezone(timezone_str)
            return {
                'valid': True,
                'timezone': timezone_str
            }
        except ImportError:
            pass  # Fall through to basic validation
        except pytz.exceptions.UnknownTimeZoneError:
            return {
                'valid': False,
                'error': f'Unknown timezone: {timezone_str}'
            }
        
        # Basic validation fallback
        common_timezones = [
            'UTC', 'GMT', 'US/Eastern', 'US/Central', 'US/Mountain', 'US/Pacific',
            'Europe/London', 'Europe/Paris', 'Asia/Tokyo', 'Asia/Shanghai'
        ]
        
        if timezone_str in common_timezones:
            return {
                'valid': True,
                'timezone': timezone_str
            }
        
        return {
            'valid': False,
            'error': 'Timezone validation requires pytz or zoneinfo'
        }
    
    @staticmethod
    def validate_coordinates(latitude: float, longitude: float) -> Dict[str, Any]:
        """
        Validate GPS coordinates.
        
        Args:
            latitude: Latitude value
            longitude: Longitude value
            
        Returns:
            Dictionary with validation result
        """
        try:
            lat = float(latitude)
            lng = float(longitude)
            
            if not (-90 <= lat <= 90):
                return {
                    'valid': False,
                    'error': 'Latitude must be between -90 and 90 degrees'
                }
            
            if not (-180 <= lng <= 180):
                return {
                    'valid': False,
                    'error': 'Longitude must be between -180 and 180 degrees'
                }
            
            return {
                'valid': True,
                'latitude': lat,
                'longitude': lng,
                'formatted': f"{lat:.6f}, {lng:.6f}"
            }
            
        except (ValueError, TypeError):
            return {
                'valid': False,
                'error': 'Invalid coordinate format'
            }


class DataSanitizer:
    """Data sanitization utilities."""
    
    @staticmethod
    def sanitize_html(html_content: str, allowed_tags: Optional[List[str]] = None) -> str:
        """
        Sanitize HTML content by removing potentially dangerous tags and attributes.
        
        Args:
            html_content: HTML content to sanitize
            allowed_tags: List of allowed HTML tags
            
        Returns:
            Sanitized HTML content
        """
        if not html_content:
            return ""
        
        if allowed_tags is None:
            allowed_tags = ['p', 'br', 'strong', 'em', 'u', 'ol', 'ul', 'li', 'h1', 'h2', 'h3']
        
        # Remove script tags and their content
        html_content = re.sub(r'<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>', '', html_content, flags=re.IGNORECASE)
        
        # Remove style tags and their content
        html_content = re.sub(r'<style\b[^<]*(?:(?!<\/style>)<[^<]*)*<\/style>', '', html_content, flags=re.IGNORECASE)
        
        # Remove potentially dangerous attributes
        dangerous_attrs = ['onclick', 'onload', 'onerror', 'onmouseover', 'javascript:', 'vbscript:', 'data:']
        for attr in dangerous_attrs:
            html_content = re.sub(f'{attr}[^>]*', '', html_content, flags=re.IGNORECASE)
        
        return html_content
    
    @staticmethod
    def normalize_unicode(text: str) -> str:
        """
        Normalize unicode text to consistent format.
        
        Args:
            text: Text to normalize
            
        Returns:
            Normalized text
        """
        if not text:
            return ""
        
        # Normalize to NFC form (canonical decomposition followed by canonical composition)
        return unicodedata.normalize('NFC', text)
    
    @staticmethod
    def clean_whitespace(text: str) -> str:
        """
        Clean and normalize whitespace in text.
        
        Args:
            text: Text to clean
            
        Returns:
            Cleaned text
        """
        if not text:
            return ""
        
        # Replace multiple whitespace characters with single space
        text = re.sub(r'\s+', ' ', text)
        
        # Remove leading and trailing whitespace
        text = text.strip()
        
        return text