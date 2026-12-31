import os

from dotenv import load_dotenv

# Read the .env file and put its values into environment variables
load_dotenv()


def get_required_env(key: str) -> str:
    """Return the value of an env variable, or stop the app if it is missing."""
    value = os.getenv(key)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {key}")
    return value


# MongoDB (the database name is already inside the URI, e.g. .../authentication_db)
MONGODB_URI = get_required_env("MONGODB_URI")

# Application
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

# Session
SESSION_SECRET = get_required_env("SESSION_SECRET")
SESSION_EXPIRE_MINUTES = int(os.getenv("SESSION_EXPIRE_MINUTES", "60"))

# Cookie
SESSION_COOKIE_NAME = "my_cookie"
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"  # true only with HTTPS
COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax").lower()          # Step 5.2

# Step 5.2: stop the app at startup if the cookie settings are unsafe or wrong
if COOKIE_SAMESITE not in ("lax", "strict", "none"):
    raise RuntimeError("COOKIE_SAMESITE must be 'lax', 'strict' or 'none'")
if COOKIE_SAMESITE == "none" and not COOKIE_SECURE:
    raise RuntimeError("COOKIE_SAMESITE=none requires COOKIE_SECURE=true (browsers reject it otherwise)")

# Step 5.3: CSRF double-submit cookie (readable by JavaScript on purpose)
CSRF_COOKIE_NAME = "csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"

# Google login flow (temporary data between /auth/google and the callback)
GOOGLE_STATE_COOKIE_NAME = "google_oauth_state"
GOOGLE_LOGIN_EXPIRE_MINUTES = 10  # user must finish Google login within 10 min
GOOGLE_CLIENT_ID = get_required_env("GOOGLE_CLIENT_ID")
GOOGLE_REDIRECT_URI = get_required_env("GOOGLE_REDIRECT_URI")
GOOGLE_CLIENT_SECRET = get_required_env("GOOGLE_CLIENT_SECRET")

# JWT (Phase 4)
JWT_SECRET = get_required_env("JWT_SECRET")          # signs OUR access tokens (HS256)
JWT_ALGORITHM = "HS256"                              # HMAC + SHA-256 (one shared secret)
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
REFRESH_COOKIE_NAME = "refresh_token"