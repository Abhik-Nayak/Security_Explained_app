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

async def find_user_by_google_sub(google_sub: str):
    """Return the user who has this Google account linked, or None."""
    users = get_users_collection()
    return await users.find_one({
        "auth_providers.provider": "google",
        "auth_providers.provider_user_id": google_sub,
    })

async def link_google_to_user(user: dict, google_sub: str) -> dict:
    """Add Google as a login method to an existing account and return the updated user."""
    users = get_users_collection()
    google_provider = {"provider": "google", "provider_user_id": google_sub}
    await users.update_one(
        {"_id": user["_id"]},
        {"$push": {"auth_providers": google_provider}},  # $push = append to the array
    )
    user["auth_providers"] = user.get("auth_providers", []) + [google_provider]
    return user

async def create_google_user(name: str, email: str, google_sub: str) -> dict:
    """Save a new Google-only user (no password) and return the saved document."""
    users = get_users_collection()
    new_user = {
        "name": name,
        "email": email,
        "password_hash": None,  # Google-only account -> cannot use /auth/login
        "auth_providers": [{"provider": "google", "provider_user_id": google_sub}],
        "is_active": True,
        "created_at": datetime.now(timezone.utc),
    }
    result = await users.insert_one(new_user)
    new_user["_id"] = result.inserted_id
    return new_user

async def find_or_create_google_user(claims: dict):
    """Return (user, action) where action is 'logged_in', 'linked' or 'created'."""
    google_sub = claims["sub"]
    email = claims["email"].lower()
    name = claims.get("name") or email.split("@")[0]

    # Case 1: returning Google user
    user = await find_user_by_google_sub(google_sub)
    if user:
        return user, "logged_in"

    # Case 2: email already registered with password -> link Google to it
    user = await find_user_by_email(email)
    if user:
        user = await link_google_to_user(user, google_sub)
        return user, "linked"

    # Case 3: brand new user
    user = await create_google_user(name, email, google_sub)
    return user, "created"


# Step 5.6 — make every access token issued before NOW invalid (used by "logout from all devices")
async def mark_all_tokens_revoked(user_id):
    """Save 'tokens_revoked_at = now' on the user. JWTs with iat before this time are rejected."""
    users = get_users_collection()
    await users.update_one(
        {"_id": user_id},
        {"$set": {"tokens_revoked_at": datetime.now(timezone.utc)}},
    )
    print(f"[SECURITY 5.6] user {user_id}: all access tokens issued before now are revoked")
