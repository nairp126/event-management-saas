"""Encryption and decryption utilities for sensitive data."""

import base64
import hashlib
import hmac
import logging
import secrets
from typing import Dict, Any, Optional, Tuple
from datetime import datetime, timedelta

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from app.config.settings import settings

logger = logging.getLogger(__name__)

class EncryptionUtils:
    """Encryption utilities for the application."""
    
    # Default values for encryption settings
    # Default values for encryption settings
    # REMOVED: DEFAULT_ENCRYPTION_KEY and DEFAULT_SALT to prevent insecurity.

    
    def __init__(self, key: Optional[str] = None):
        """
        Initialize encryption utilities.
        
        Args:
            key: Optional encryption key (uses settings if not provided)
        """
        try:
            if key:
                self._key = key.encode()
            else:
                self._key = self._derive_key_from_settings()
            
            self._fernet = Fernet(self._key)
        except Exception as e:
            logger.error(f"Encryption initialization failed: {e}")
            raise ValueError(f"Failed to initialize encryption utilities: {e}")
    
    def _derive_key_from_settings(self) -> bytes:
        """Derive encryption key from application settings."""
        password = getattr(settings, 'ENCRYPTION_KEY', None)
        salt = getattr(settings, 'ENCRYPTION_SALT', None)

        if not password or not salt:
             # In production, we must fail if keys are missing. 
             # For dev/test, we can't really fallback safely without risking prod use of defaults.
             # Better to fail fast.
             if settings.is_production():
                 raise ValueError("ENCRYPTION_KEY and ENCRYPTION_SALT must be set in production.")
             else:
                 logger.warning("Using insecure default encryption keys! Do not use in production.")
                 password = 'dev-insecure-default-key'
                 salt = 'dev-insecure-default-salt'

        password = password.encode()
        salt = salt.encode()

        
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        
        key = base64.urlsafe_b64encode(kdf.derive(password))
        return key
    
    def encrypt_string(self, plaintext: str) -> str:
        """
        Encrypt a string.
        
        Args:
            plaintext: String to encrypt
            
        Returns:
            Base64 encoded encrypted string
        """
        try:
            encrypted_data = self._fernet.encrypt(plaintext.encode())
            return base64.urlsafe_b64encode(encrypted_data).decode()
        except Exception as e:
            logger.error(f"String encryption failed: {e}")
            raise
    
    def decrypt_string(self, encrypted_data: str) -> str:
        """
        Decrypt a string.
        
        Args:
            encrypted_data: Base64 encoded encrypted string
            
        Returns:
            Decrypted plaintext string
        """
        try:
            decoded_data = base64.urlsafe_b64decode(encrypted_data.encode())
            decrypted_data = self._fernet.decrypt(decoded_data)
            return decrypted_data.decode()
        except Exception as e:
            logger.error(f"String decryption failed: {e}")
            raise
    
    def encrypt_json(self, data: Dict[str, Any]) -> str:
        """
        Encrypt JSON data.
        
        Args:
            data: Dictionary to encrypt
            
        Returns:
            Base64 encoded encrypted JSON
        """
        import json
        try:
            json_string = json.dumps(data, separators=(',', ':'))
            return self.encrypt_string(json_string)
        except Exception as e:
            logger.error(f"JSON encryption failed: {e}")
            raise
    
    def decrypt_json(self, encrypted_data: str) -> Dict[str, Any]:
        """
        Decrypt JSON data.
        
        Args:
            encrypted_data: Base64 encoded encrypted JSON
            
        Returns:
            Decrypted dictionary
        """
        import json
        try:
            json_string = self.decrypt_string(encrypted_data)
            return json.loads(json_string)
        except Exception as e:
            logger.error(f"JSON decryption failed: {e}")
            raise
    
    def encrypt_with_timestamp(self, plaintext: str, ttl_seconds: Optional[int] = None) -> str:
        """
        Encrypt data with timestamp for expiration checking.
        
        Args:
            plaintext: Data to encrypt
            ttl_seconds: Time-to-live in seconds (optional)
            
        Returns:
            Encrypted data with timestamp
        """
        try:
            timestamp = datetime.utcnow().isoformat()
            expires_at = None
            
            if ttl_seconds:
                expires_at = (datetime.utcnow() + timedelta(seconds=ttl_seconds)).isoformat()
            
            data_with_timestamp = {
                'data': plaintext,
                'timestamp': timestamp,
                'expires_at': expires_at
            }
            
            return self.encrypt_json(data_with_timestamp)
        except Exception as e:
            logger.error(f"Timestamp encryption failed: {e}")
            raise
    
    def decrypt_with_timestamp(self, encrypted_data: str) -> Tuple[str, bool]:
        """
        Decrypt data and check if it's expired.
        
        Args:
            encrypted_data: Encrypted data with timestamp
            
        Returns:
            Tuple of (decrypted_data, is_valid)
        """
        try:
            decrypted_json = self.decrypt_json(encrypted_data)
            
            plaintext = decrypted_json.get('data')
            expires_at_str = decrypted_json.get('expires_at')
            
            # Check expiration
            is_valid = True
            if expires_at_str:
                expires_at = datetime.fromisoformat(expires_at_str)
                is_valid = datetime.utcnow() <= expires_at
            
            return plaintext, is_valid
            
        except Exception as e:
            logger.error(f"Timestamp decryption failed: {e}")
            return "", False
    
    @staticmethod
    def generate_key() -> str:
        """
        Generate a new Fernet key.
        
        Returns:
            Base64 encoded Fernet key
        """
        return Fernet.generate_key().decode()
    
    @staticmethod
    def hash_password(password: str, salt: Optional[str] = None) -> Tuple[str, str]:
        """
        Hash password using Scrypt.
        
        Args:
            password: Password to hash
            salt: Optional salt (generated if not provided)
            
        Returns:
            Tuple of (hashed_password, salt)
        """
        if not salt:
            salt = secrets.token_hex(16)
        
        salt_bytes = salt.encode()
        
        kdf = Scrypt(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt_bytes,
            n=2**14,
            r=8,
            p=1
        )
        
        key = kdf.derive(password.encode())
        hashed_password = base64.urlsafe_b64encode(key).decode()
        
        return hashed_password, salt
    
    @staticmethod
    def verify_password(password: str, hashed_password: str, salt: str) -> bool:
        """
        Verify password against hash.
        
        Args:
            password: Password to verify
            hashed_password: Stored hash
            salt: Salt used for hashing
            
        Returns:
            True if password matches, False otherwise
        """
        try:
            expected_hash, _ = EncryptionUtils.hash_password(password, salt)
            return hmac.compare_digest(hashed_password, expected_hash)
        except Exception as e:
            logger.error(f"Password verification failed: {e}")
            return False

class RSAEncryption:
    """RSA encryption utilities for key exchange and digital signatures."""
    
    def __init__(self, private_key_pem: Optional[str] = None, public_key_pem: Optional[str] = None):
        """
        Initialize RSA encryption.
        
        Args:
            private_key_pem: PEM encoded private key
            public_key_pem: PEM encoded public key
        """
        self.private_key = None
        self.public_key = None
        
        if private_key_pem:
            self.private_key = serialization.load_pem_private_key(
                private_key_pem.encode(),
                password=None
            )
        
        if public_key_pem:
            self.public_key = serialization.load_pem_public_key(
                public_key_pem.encode()
            )
    
    @staticmethod
    def generate_key_pair(key_size: int = 2048) -> Tuple[str, str]:
        """
        Generate RSA key pair.
        
        Args:
            key_size: RSA key size in bits
            
        Returns:
            Tuple of (private_key_pem, public_key_pem)
        """
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=key_size
        )
        
        private_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        ).decode()
        
        public_key = private_key.public_key()
        public_pem = public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode()
        
        return private_pem, public_pem
    
    def encrypt_with_public_key(self, plaintext: str) -> str:
        """
        Encrypt data with public key.
        
        Args:
            plaintext: Data to encrypt
            
        Returns:
            Base64 encoded encrypted data
        """
        if not self.public_key:
            raise ValueError("Public key not loaded")
        
        try:
            encrypted_data = self.public_key.encrypt(
                plaintext.encode(),
                padding.OAEP(
                    mgf=padding.MGF1(algorithm=hashes.SHA256()),
                    algorithm=hashes.SHA256(),
                    label=None
                )
            )
            return base64.urlsafe_b64encode(encrypted_data).decode()
        except Exception as e:
            logger.error(f"RSA encryption failed: {e}")
            raise
    
    def decrypt_with_private_key(self, encrypted_data: str) -> str:
        """
        Decrypt data with private key.
        
        Args:
            encrypted_data: Base64 encoded encrypted data
            
        Returns:
            Decrypted plaintext
        """
        if not self.private_key:
            raise ValueError("Private key not loaded")
        
        try:
            decoded_data = base64.urlsafe_b64decode(encrypted_data.encode())
            decrypted_data = self.private_key.decrypt(
                decoded_data,
                padding.OAEP(
                    mgf=padding.MGF1(algorithm=hashes.SHA256()),
                    algorithm=hashes.SHA256(),
                    label=None
                )
            )
            return decrypted_data.decode()
        except Exception as e:
            logger.error(f"RSA decryption failed: {e}")
            raise
    
    def sign_data(self, data: str) -> str:
        """
        Sign data with private key.
        
        Args:
            data: Data to sign
            
        Returns:
            Base64 encoded signature
        """
        if not self.private_key:
            raise ValueError("Private key not loaded")
        
        try:
            signature = self.private_key.sign(
                data.encode(),
                padding.PSS(
                    mgf=padding.MGF1(hashes.SHA256()),
                    salt_length=padding.PSS.MAX_LENGTH
                ),
                hashes.SHA256()
            )
            return base64.urlsafe_b64encode(signature).decode()
        except Exception as e:
            logger.error(f"RSA signing failed: {e}")
            raise
    
    def verify_signature(self, data: str, signature: str) -> bool:
        """
        Verify signature with public key.
        
        Args:
            data: Original data
            signature: Base64 encoded signature
            
        Returns:
            True if signature is valid, False otherwise
        """
        if not self.public_key:
            raise ValueError("Public key not loaded")
        
        try:
            decoded_signature = base64.urlsafe_b64decode(signature.encode())
            self.public_key.verify(
                decoded_signature,
                data.encode(),
                padding.PSS(
                    mgf=padding.MGF1(hashes.SHA256()),
                    salt_length=padding.PSS.MAX_LENGTH
                ),
                hashes.SHA256()
            )
            return True
        except Exception as e:
            logger.error(f"RSA signature verification failed: {e}")
            return False

class TokenEncryption:
    """Specialized encryption for tokens and sensitive identifiers."""
    
    def __init__(self):
        self.encryption_utils = EncryptionUtils()
    
    def create_secure_token(self, data: Dict[str, Any], ttl_seconds: Optional[int] = None) -> str:
        """
        Create encrypted token with data and expiration.
        
        Args:
            data: Data to include in token
            ttl_seconds: Token time-to-live in seconds
            
        Returns:
            Encrypted token string
        """
        try:
            token_data = {
                'payload': data,
                'created_at': datetime.utcnow().isoformat(),
                'token_id': secrets.token_hex(16)
            }
            
            if ttl_seconds:
                token_data['expires_at'] = (
                    datetime.utcnow() + timedelta(seconds=ttl_seconds)
                ).isoformat()
            
            return self.encryption_utils.encrypt_json(token_data)
            
        except Exception as e:
            logger.error(f"Secure token creation failed: {e}")
            raise
    
    def validate_secure_token(self, token: str) -> Tuple[Optional[Dict[str, Any]], bool]:
        """
        Validate and decrypt secure token.
        
        Args:
            token: Encrypted token string
            
        Returns:
            Tuple of (payload_data, is_valid)
        """
        try:
            decrypted_data = self.encryption_utils.decrypt_json(token)
            
            payload = decrypted_data.get('payload')
            expires_at_str = decrypted_data.get('expires_at')
            
            # Check expiration
            is_valid = True
            if expires_at_str:
                expires_at = datetime.fromisoformat(expires_at_str)
                is_valid = datetime.utcnow() <= expires_at
            
            return payload, is_valid
            
        except Exception as e:
            logger.error(f"Secure token validation failed: {e}")
            return None, False

class FieldEncryption:
    """Utilities for encrypting specific database fields."""
    
    def __init__(self):
        self.encryption_utils = EncryptionUtils()
    
    def encrypt_email(self, email: str) -> str:
        """Encrypt email address."""
        return self.encryption_utils.encrypt_string(email.lower())
    
    def decrypt_email(self, encrypted_email: str) -> str:
        """Decrypt email address."""
        return self.encryption_utils.decrypt_string(encrypted_email)
    
    def encrypt_phone(self, phone: str) -> str:
        """Encrypt phone number."""
        # Remove non-numeric characters before encryption
        clean_phone = ''.join(filter(str.isdigit, phone))
        return self.encryption_utils.encrypt_string(clean_phone)
    
    def decrypt_phone(self, encrypted_phone: str) -> str:
        """Decrypt phone number."""
        return self.encryption_utils.decrypt_string(encrypted_phone)
    
    def encrypt_personal_data(self, data: str) -> str:
        """Encrypt personal data like names, addresses."""
        return self.encryption_utils.encrypt_string(data)
    
    def decrypt_personal_data(self, encrypted_data: str) -> str:
        """Decrypt personal data."""
        return self.encryption_utils.decrypt_string(encrypted_data)

# Global instances
encryption_utils = EncryptionUtils()
token_encryption = TokenEncryption()
field_encryption = FieldEncryption()