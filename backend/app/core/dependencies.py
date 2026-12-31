import hmac

from bson import ObjectId
from fastapi import HTTPException, Request

from app.core.config import SESSION_COOKIE_NAME, CSRF_COOKIE_NAME, CSRF_HEADER_NAME
from app.core.log_helpers import short
from app.services.session_service import find_active_session
from app.services.token_service import verify_access_token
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

# STEP 4.4 — protect routes with a JWT access token (NO database lookup for the token itself)
async def get_current_user_from_access_token(request: Request) -> dict:
    """Read 'Authorization: Bearer <token>', verify the JWT, load the user. Returns {user, claims}."""

    # 1. Read the Authorization header
    auth_header = request.headers.get("Authorization", "")
    print(f"\n[JWT 4] {request.method} {request.url.path} -> Authorization header: {short(auth_header) if auth_header else 'MISSING'}")
    if not auth_header.startswith("Bearer "):
        print("[JWT 4] FAILED -> no 'Bearer <token>' header -> 401")
        raise HTTPException(status_code=401, detail="Unauthorized: access token missing")

    access_token = auth_header.removeprefix("Bearer ").strip()

    # 2. Verify signature + exp + type (pure math, no MongoDB needed)
    try:
        claims = verify_access_token(access_token)
    except ValueError as error:
        print(f"[JWT 4] FAILED -> {error} -> 401")
        raise HTTPException(status_code=401, detail=f"Unauthorized: {error}")
    print(f"[JWT 4] access token VERIFIED: signature OK, exp OK, type OK -> sub={claims['sub']}")

    # 3. Load the user (to catch deleted / disabled accounts)
    user = await find_user_by_id(ObjectId(claims["sub"]))
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized: user no longer exists")
    if not user.get("is_active", True):
        raise HTTPException(status_code=403, detail="Forbidden: your account is disabled")

    # 4. Step 5.6: tokens issued BEFORE "logout from all devices" are no longer accepted
    tokens_revoked_at = user.get("tokens_revoked_at")
    if tokens_revoked_at and claims["iat"] < tokens_revoked_at.timestamp():
        print("[SECURITY 5.6] access token was issued before 'logout from all devices' -> 401")
        raise HTTPException(status_code=401, detail="Unauthorized: access token was revoked, please log in again")

    return {"user": user, "claims": claims}


# STEP 5.3 — CSRF double-submit check for routes that rely on cookies
async def verify_csrf_token(request: Request):
    """Cookie 'csrf_token' must equal header 'X-CSRF-Token', else 403.

    Why it works: another site can make the browser SEND our cookies,
    but it can't READ them -> it can't copy the value into the header.
    """
    cookie_token = request.cookies.get(CSRF_COOKIE_NAME)
    header_token = request.headers.get(CSRF_HEADER_NAME)
    print(f"[SECURITY 5.3] {request.method} {request.url.path} -> CSRF cookie={short(cookie_token)}  header={short(header_token)}")

    if not cookie_token or not header_token or not hmac.compare_digest(cookie_token, header_token):
        print("[SECURITY 5.3] FAILED -> CSRF token missing or does not match -> 403")
        raise HTTPException(status_code=403, detail="Forbidden: CSRF token missing or invalid")

    print("[SECURITY 5.3] CSRF check passed")
