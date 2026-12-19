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