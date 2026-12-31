import base64
import hashlib
import hmac
import secrets

import bcrypt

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

# ---------- Google OAuth helpers (PKCE, state, nonce) ----------
# state  → CSRF on the callback -> (we check: callback state == state we sent)
def generate_state() -> str:
    """Random value sent to Google and checked on callback (stops CSRF)."""
    return secrets.token_urlsafe(32)

# nonce → ID token replay -> (we check: nonce inside ID token == nonce we sent)
def generate_nonce() -> str:
    """Random value Google puts inside the ID token (stops token replay)."""
    return secrets.token_urlsafe(32)

# code_verifier  → stolen authorization code (only we know the secret that matches the challenge)
def generate_code_verifier() -> str:
    """PKCE secret: stays on our server, sent to Google only when exchanging the code."""
    return secrets.token_urlsafe(64)  # ~86 characters (PKCE allows 43–128)

# code_challenge → SHA-256 of code_verifier  (sent to Google up front)
def create_code_challenge(code_verifier: str) -> str:
    """PKCE challenge = BASE64URL( SHA256(code_verifier) ) without '=' padding."""
    sha256_bytes = hashlib.sha256(code_verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(sha256_bytes).decode("ascii").rstrip("=")


# ---------- Step 5.3: CSRF token ----------
def generate_csrf_token() -> str:
    """Random value for the CSRF double-submit check (cookie value == header value)."""
    return secrets.token_urlsafe(32)
