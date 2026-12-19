from datetime import datetime, timezone

from app.database.mongodb import get_users_collection
from bson import ObjectId

async def find_user_by_email(email: str):
    """Return the user document for this email, or None if not found."""
    users = get_users_collection()
    return await users.find_one({"email": email})

async def find_user_by_id(user_id: ObjectId):
    """Return the user document for this _id, or None if not found."""
    users = get_users_collection()
    return await users.find_one({"_id": user_id})

async def create_local_user(name: str, email: str, password_hash: str) -> dict:
    """Save a new email/password user in MongoDB and return the saved document."""
    users = get_users_collection()
    new_user = {
        "name": name,
        "email": email,
        "password_hash": password_hash,
        "auth_providers": [{"provider": "local"}],
        "is_active": True,
        "created_at": datetime.now(timezone.utc),
    }
    result = await users.insert_one(new_user)
    new_user["_id"] = result.inserted_id
    return new_user

def to_public_user(user: dict) -> dict:
    """Convert a MongoDB user into safe JSON (no password_hash, id as string)."""
    return {
        "id": str(user["_id"]),
        "name": user["name"],
        "email": user["email"],
        "created_at": user["created_at"].isoformat(),
    }