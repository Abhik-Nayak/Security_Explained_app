from datetime import datetime, timedelta, timezone

from app.core.config import SESSION_EXPIRE_MINUTES
from app.core.security import generate_session_id, hash_session_id
from app.database.mongodb import get_sessions_collection


async def create_session(user_id) -> str:
    """Save a new session in MongoDB and return the RAW session ID (for the cookie)."""
    sessions = get_sessions_collection()

    session_id = generate_session_id()
    now = datetime.now(timezone.utc)

    new_session = {
        "user_id": user_id,                          # ObjectId of the user
        "session_id_hash": hash_session_id(session_id),
        "created_at": now,
        "expires_at": now + timedelta(minutes=SESSION_EXPIRE_MINUTES),
        "revoked": False,
    }
    await sessions.insert_one(new_session)

    return session_id  # raw value: only the browser keeps this

async def find_active_session(session_id: str):
    """Return the session if it exists, is not revoked and not expired. Else None."""
    sessions = get_sessions_collection()
    return await sessions.find_one({
        "session_id_hash": hash_session_id(session_id),
        "revoked": False,
        "expires_at": {"$gt": datetime.now(timezone.utc)},  # $gt = greater than (still in future)
    })

async def revoke_session(session_id: str):
    """Mark a session as revoked so it can never be used again."""
    sessions = get_sessions_collection()
    await sessions.update_one(
        {"session_id_hash": hash_session_id(session_id)},       # which session
        {"$set": {"revoked": True, "revoked_at": datetime.now(timezone.utc)}},  # what to change
    )

# Step 5.5 — "logout from all devices"
async def revoke_all_sessions_for_user(user_id) -> int:
    """Revoke EVERY active session of this user. Returns how many were revoked."""
    sessions = get_sessions_collection()
    result = await sessions.update_many(
        {"user_id": user_id, "revoked": False},
        {"$set": {"revoked": True, "revoked_at": datetime.now(timezone.utc), "revoked_reason": "logout_all"}},
    )
    print(f"[SECURITY 5.5] revoked {result.modified_count} session(s) for user {user_id}")
    return result.modified_count
