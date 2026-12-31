from pymongo import AsyncMongoClient

from app.core.config import MONGODB_URI

# One client for the whole app (it keeps a pool of connections inside)
client = AsyncMongoClient(MONGODB_URI, tz_aware=True)

# Picks the database name from the end of the URI (.../authentication_db)
database = client.get_default_database()

def get_users_collection():
    """Return the 'users' collection."""
    return database["users"]

def get_sessions_collection():
    """Return the 'sessions' collection (used in Phase 2)."""
    return database["sessions"]

def get_google_login_requests_collection():
    """Return 'google_login_requests' (temporary nonce + code_verifier per login attempt)."""
    return database["google_login_requests"]

def get_refresh_tokens_collection():
    """Return 'refresh_tokens' (hashed refresh tokens, used in Phase 4 JWT)."""
    return database["refresh_tokens"]

async def ping_database() -> bool:
    """Send a 'ping' to MongoDB. Returns True if it answers."""
    try:
        await client.admin.command("ping")
        return True
    except Exception as error:
        print(f"MongoDB ping failed: {error}")
        return False

async def close_database_connection():
    """Close the MongoDB connection when the server stops."""
    await client.close()

async def create_database_indexes():
    """Create all indexes once at startup (safe to run every time)."""
    users = get_users_collection()
    sessions = get_sessions_collection()

    # users: no two accounts with the same email
    await users.create_index("email", unique=True)

    # users: fast lookup by Google sub + one Google account can belong to only ONE user
    await users.create_index(
        "auth_providers.provider_user_id",
        unique=True,
        partialFilterExpression={"auth_providers.provider_user_id": {"$exists": True}},
    )

    # sessions: fast lookup on every request (get_current_user)
    await sessions.create_index("session_id_hash", unique=True)

    # sessions: TTL index -> MongoDB deletes the document when expires_at is reached
    await sessions.create_index("expires_at", expireAfterSeconds=0)

    # google_login_requests: lookup by state + auto-delete after expires_at
    google_requests = get_google_login_requests_collection()
    await google_requests.create_index("state", unique=True)
    await google_requests.create_index("expires_at", expireAfterSeconds=0)

    # refresh_tokens: lookup by hash + auto-delete expired + find all tokens of one user
    refresh_tokens = get_refresh_tokens_collection()
    await refresh_tokens.create_index("token_hash", unique=True)
    await refresh_tokens.create_index("expires_at", expireAfterSeconds=0)
    await refresh_tokens.create_index("user_id")

    print("MongoDB indexes are ready")

async def cleanup_expired_auth_data():
    """Step 5.6: delete expired sessions / refresh tokens / Google login requests at startup.

    The TTL indexes already do this in the background (about every 60 s);
    this just makes sure nothing old is left when the server starts.
    """
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    expired = {"expires_at": {"$lt": now}}

    sessions_result = await get_sessions_collection().delete_many(expired)
    refresh_result = await get_refresh_tokens_collection().delete_many(expired)
    google_result = await get_google_login_requests_collection().delete_many(expired)

    print(f"[SECURITY 5.6] cleanup: deleted {sessions_result.deleted_count} expired session(s), "
          f"{refresh_result.deleted_count} expired refresh token(s), "
          f"{google_result.deleted_count} expired Google login request(s)")
