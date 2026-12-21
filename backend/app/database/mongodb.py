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

    # sessions: fast lookup on every request (get_current_user)
    await sessions.create_index("session_id_hash", unique=True)

    # sessions: TTL index -> MongoDB deletes the document when expires_at is reached
    await sessions.create_index("expires_at", expireAfterSeconds=0)

    print("MongoDB indexes are ready")