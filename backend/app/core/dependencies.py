from fastapi import HTTPException, Request

from app.core.config import SESSION_COOKIE_NAME
from app.services.session_service import find_active_session
from app.services.user_service import find_user_by_id


async def get_current_user(request: Request) -> dict:
    """Find the logged-in user from the session cookie, or stop with 401/403."""

    # 1. Read the cookie the browser sent
    session_id = request.cookies.get(SESSION_COOKIE_NAME)
    if not session_id:
        raise HTTPException(status_code=401, detail="Unauthorized: please log in first")

    # 2. Check the session in MongoDB
    session = await find_active_session(session_id)
    if not session:
        raise HTTPException(
            status_code=401,
            detail="Unauthorized: session expired or invalid, please log in again",
        )

    # 3. Load the user who owns this session
    user = await find_user_by_id(session["user_id"])
    if not user:
        raise HTTPException(
            status_code=401, detail="Unauthorized: user no longer exists"
        )

    # 4. Block disabled accounts
    if not user.get("is_active", True):
        raise HTTPException(status_code=403, detail="Forbidden: your account is disabled")

    return user