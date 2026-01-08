"""Security utilities for password hashing, token generation, and data protection."""

import secrets
import hashlib
import hmac
import base64
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from passlib.context import CryptContext

from app.config.settings import settings

logger = logging.getLogger(__name__)

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class SecurityUtils:
    """Security utilities for the application."""
    
    @staticmethod
    def hash_password(password: str) -> str:
        """
        Hash password using bcrypt.
        
        Args:
            password: Plain text password
            
        Returns:
            Hashed password string
        """
        return pwd_context.hash(password)
    
    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """
        Verify password against hash.
        
        Args:
            plain_password: Plain text password to verify
            hashed_password: Stored hash to verify against
            
        Returns:
            True if password matches, False otherwise
        """
        try:
            return pwd_context.verify(plain_password, hashed_password)
        except Exception as e:
            logger.error(f"Password verification error: {e}")
            return False
    
    @staticmethod
    def generate_secure_token(length: int = 32) -> str:
        """
        Generate cryptographically secure random token.
        
        Args:
            length: Length of token in bytes
            
        Returns:
            Base64 encoded token string
        """
        token_bytes = secrets.token_bytes(length)
        return base64.urlsafe_b64encode(token_bytes).decode('utf-8')
    
    @staticmethod
    def generate_api_key(prefix: str = "ems") -> str:
        """
        Generate API key with prefix.
        
        Args:
            prefix: Prefix for the API key
            
        Returns:
            Formatted API key string
        """
        key_part = secrets.token_hex(20)
        return f"{prefix}_{key_part}"
    
    @staticmethod
    def generate_secure_hash(data: str, salt: Optional[str] = None) -> str:
        """
        Generate secure SHA-256 hash with optional salt.
        
        Args:
            data: Data to hash
            salt: Optional salt (generated if not provided)
            
        Returns:
            Hex-encoded hash string
        """
        if not salt:
            salt = secrets.token_hex(16)
        
        hash_data = f"{data}{salt}".encode('utf-8')
        hash_object = hashlib.sha256(hash_data)
        return hash_object.hexdigest()
    
    @staticmethod
    def create_hmac_signature(data: str, secret: str) -> str:
        """
        Create HMAC signature for data integrity.
        
        Args:
            data: Data to sign
            secret: Secret key for signing
            
        Returns:
            Base64 encoded HMAC signature
        """
        message = data.encode('utf-8')
        secret_key = secret.encode('utf-8')
        
        signature = hmac.new(
            secret_key,
            message,
            hashlib.sha256
        ).digest()
        
        return base64.b64encode(signature).decode('utf-8')
    
    @staticmethod
    def verify_hmac_signature(data: str, signature: str, secret: str) -> bool:
        """
        Verify HMAC signature.
        
        Args:
            data: Original data
            signature: Signature to verify
            secret: Secret key used for signing
            
        Returns:
            True if signature is valid, False otherwise
        """
        try:
            expected_signature = SecurityUtils.create_hmac_signature(data, secret)
            return hmac.compare_digest(signature, expected_signature)
        except Exception as e:
            logger.error(f"HMAC verification error: {e}")
            return False

class EncryptionUtils:
    """Encryption utilities for sensitive data."""
    
    def __init__(self, encryption_key: Optional[str] = None):
        """
        Initialize encryption utilities.
        
        Args:
            encryption_key: Base64 encoded encryption key
        """
        if encryption_key:
            self.key = encryption_key.encode()
        else:
            # Generate key from settings or create new one
            self.key = self._derive_key_from_settings()
        
        self.cipher_suite = Fernet(self.key)
    
    def _derive_key_from_settings(self) -> bytes:
        """Derive encryption key from application settings."""
        password = getattr(settings, 'ENCRYPTION_KEY', 'default-key').encode()
        salt = getattr(settings, 'ENCRYPTION_SALT', 'default-salt').encode()
        
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(password))
        return key
    
    def encrypt(self, data: str) -> str:
        """
        Encrypt sensitive data.
        
        Args:
            data: Data to encrypt
            
        Returns:
            Base64 encoded encrypted data
        """
        try:
            encrypted_data = self.cipher_suite.encrypt(data.encode())
            return base64.urlsafe_b64encode(encrypted_data).decode()
        except Exception as e:
            logger.error(f"Encryption error: {e}")
            raise
    
    def decrypt(self, encrypted_data: str) -> str:
        """
        Decrypt sensitive data.
        
        Args:
            encrypted_data: Base64 encoded encrypted data
            
        Returns:
            Decrypted data string
        """
        try:
            decoded_data = base64.urlsafe_b64decode(encrypted_data.encode())
            decrypted_data = self.cipher_suite.decrypt(decoded_data)
            return decrypted_data.decode()
        except Exception as e:
            logger.error(f"Decryption error: {e}")
            raise

class TokenManager:
    """Token management for invitations, password resets, etc."""
    
    @staticmethod
    def generate_invitation_token() -> Dict[str, Any]:
        """
        Generate invitation token with expiration.
        
        Returns:
            Dictionary with token and expiration info
        """
        token = SecurityUtils.generate_secure_token(32)
        expires_at = datetime.utcnow() + timedelta(days=7)  # 7 day expiration
        
        return {
            "token": token,
            "expires_at": expires_at,
            "token_type": "invitation"
        }
    
    @staticmethod
    def generate_password_reset_token() -> Dict[str, Any]:
        """
        Generate password reset token with expiration.
        
        Returns:
            Dictionary with token and expiration info
        """
        token = SecurityUtils.generate_secure_token(32)
        expires_at = datetime.utcnow() + timedelta(hours=1)  # 1 hour expiration
        
        return {
            "token": token,
            "expires_at": expires_at,
            "token_type": "password_reset"
        }
    
    @staticmethod
    def generate_email_verification_token() -> Dict[str, Any]:
        """
        Generate email verification token.
        
        Returns:
            Dictionary with token and expiration info
        """
        token = SecurityUtils.generate_secure_token(32)
        expires_at = datetime.utcnow() + timedelta(days=1)  # 24 hour expiration
        
        return {
            "token": token,
            "expires_at": expires_at,
            "token_type": "email_verification"
        }
    
    @staticmethod
    def is_token_expired(expires_at: datetime) -> bool:
        """
        Check if token is expired.
        
        Args:
            expires_at: Token expiration datetime
            
        Returns:
            True if expired, False otherwise
        """
        return datetime.utcnow() > expires_at

class InputSanitizer:
    """Input sanitization utilities."""
    
    @staticmethod
    def sanitize_string(input_string: str, max_length: int = 1000) -> str:
        """
        Sanitize string input.
        
        Args:
            input_string: Input string to sanitize
            max_length: Maximum allowed length
            
        Returns:
            Sanitized string
        """
        if not input_string:
            return ""
        
        # Remove null bytes and control characters
        sanitized = ''.join(char for char in input_string if ord(char) >= 32 or char in ['\t', '\n', '\r'])
        
        # Truncate to max length
        sanitized = sanitized[:max_length]
        
        # Strip whitespace
        sanitized = sanitized.strip()
        
        return sanitized
    
    @staticmethod
    def sanitize_email(email: str) -> str:
        """
        Sanitize email address.
        
        Args:
            email: Email address to sanitize
            
        Returns:
            Sanitized email address
        """
        if not email:
            return ""
        
        # Basic email sanitization
        sanitized = email.strip().lower()
        
        # Remove any dangerous characters
        dangerous_chars = ['<', '>', '"', '\'', '&', '\x00']
        for char in dangerous_chars:
            sanitized = sanitized.replace(char, '')
        
        return sanitized
    
    @staticmethod
    def sanitize_filename(filename: str) -> str:
        """
        Sanitize filename for safe storage.
        
        Args:
            filename: Filename to sanitize
            
        Returns:
            Sanitized filename
        """
        if not filename:
            return "unnamed_file"
        
        # Remove/replace dangerous characters
        dangerous_chars = ['<', '>', ':', '"', '/', '\\', '|', '?', '*', '\x00']
        sanitized = filename
        
        for char in dangerous_chars:
            sanitized = sanitized.replace(char, '_')
        
        # Remove leading/trailing spaces and dots
        sanitized = sanitized.strip(' .')
        
        # Ensure filename is not empty and not too long
        if not sanitized:
            sanitized = "unnamed_file"
        
        if len(sanitized) > 255:
            name, ext = sanitized.rsplit('.', 1) if '.' in sanitized else (sanitized, '')
            max_name_length = 255 - len(ext) - 1 if ext else 255
            sanitized = name[:max_name_length] + ('.' + ext if ext else '')
        
        return sanitized

class RateLimitSecurity:
    """Rate limiting security utilities."""
    
    @staticmethod
    def generate_rate_limit_key(user_id: str, endpoint: str) -> str:
        """
        Generate rate limit key for user and endpoint.
        
        Args:
            user_id: User identifier
            endpoint: API endpoint
            
        Returns:
            Rate limit key string
        """
        return f"rate_limit:{user_id}:{endpoint}"
    
    @staticmethod
    def calculate_rate_limit_reset(window_seconds: int) -> datetime:
        """
        Calculate when rate limit resets.
        
        Args:
            window_seconds: Rate limit window in seconds
            
        Returns:
            Reset datetime
        """
        return datetime.utcnow() + timedelta(seconds=window_seconds)

class SecurityHeaders:
    """Security headers for HTTP responses."""
    
    @staticmethod
    def get_security_headers() -> Dict[str, str]:
        """
        Get standard security headers.
        
        Returns:
            Dictionary of security headers
        """
        return {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "X-XSS-Protection": "1; mode=block",
            "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
            "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline';",
        }

class AuditLogger:
    """Security audit logging utilities."""
    
    @staticmethod
    def log_security_event(
        event_type: str,
        user_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        """
        Log security-related events.
        
        Args:
            event_type: Type of security event
            user_id: User involved in event
            ip_address: IP address of request
            details: Additional event details
        """
        try:
            logger.info(
                f"Security Event: {event_type}",
                extra={
                    "event_type": event_type,
                    "user_id": user_id,
                    "ip_address": ip_address,
                    "details": details or {},
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
        except Exception as e:
            logger.error(f"Security event logging failed: {e}")

# Global instances
encryption_utils = EncryptionUtils()
security_utils = SecurityUtils()
token_manager = TokenManager()
input_sanitizer = InputSanitizer()
audit_logger = AuditLogger()