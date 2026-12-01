from datetime import datetime, timedelta, timezone
from typing import Optional, Any
import hashlib
import hmac
import jwt
from passlib.context import CryptContext
from passlib.exc import PasswordSizeError
from .settings import get_settings

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")
ALGO = "HS256"

def hash_password(p: str) -> str:
    return pwd_context.hash(p)

def verify_password(p: str, hashed: str) -> bool:
    try:
        return pwd_context.verify(p, hashed)
    except PasswordSizeError:
        # passlib rejects secrets over 4096 chars; stored passwords are at most 255, so it cannot match
        return False

def password_fingerprint(hashed: str) -> str:
    """Opaque digest of the stored hash, carried in the token (claim "pwv").

    It changes when the password changes, and a new account that reuses a deleted user's id
    has a different hash, so older tokens stop working in both cases.
    """
    key = get_settings().secret_key.encode()
    return hmac.new(key, hashed.encode(), hashlib.sha256).hexdigest()[:32]

def create_access_token(data: dict[str, Any], expires_minutes: int) -> str:
    settings = get_settings()
    to_encode = data.copy()
    expire = datetime.now(tz=timezone.utc) + timedelta(minutes=expires_minutes)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.secret_key, algorithm=ALGO)

def decode_token(token: str) -> Optional[dict[str, Any]]:
    try:
        payload = jwt.decode(
            token, get_settings().secret_key, algorithms=[ALGO], options={"require": ["exp", "sub"]}
        )
        return payload
    except jwt.PyJWTError:
        return None
