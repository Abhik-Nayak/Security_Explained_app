from pymongo import AsyncMongoClient

from app.core.config import MONGODB_URI

# One client for the whole app (it keeps a pool of connections inside)
client = AsyncMongoClient(MONGODB_URI)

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