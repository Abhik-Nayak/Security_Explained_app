import bcrypt

import hashlib
import hmac
import secrets

from app.core.config import SESSION_SECRET

def hash_password(plain_password: str) -> str:
    """Turn a plain password into a bcrypt hash (safe to store in MongoDB)."""
    password_bytes = plain_password.encode("utf-8")   # bcrypt works with bytes
    salt = bcrypt.gensalt()                           # random salt, new every time
    hashed_bytes = bcrypt.hashpw(password_bytes, salt)
    return hashed_bytes.decode("utf-8")               # store as normal string

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Check if a plain password matches the stored hash. Returns True/False."""
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )

def generate_session_id() -> str:
    """Create a long random, unguessable session ID (sent to the browser)."""
    return secrets.token_urlsafe(32)  # 32 random bytes -> ~43 characters

def hash_session_id(session_id: str) -> str:
    """Hash the session ID before storing it (DB leak != usable sessions)."""
    return hmac.new(
        SESSION_SECRET.encode("utf-8"),
        session_id.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()