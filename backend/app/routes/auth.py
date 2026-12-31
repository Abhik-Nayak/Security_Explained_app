from fastapi import APIRouter, Depends, Request
from pymongo.errors import DuplicateKeyError
from urllib.parse import urlencode


from app.core.response import success_response, error_response
from app.services.user_service import (
    find_user_by_email,
    create_local_user,
    to_public_user,
    find_or_create_google_user,
)
from app.core.security import (
    hash_password, verify_password,
    generate_state, generate_nonce, generate_code_verifier, create_code_challenge,
    generate_csrf_token,
)
from app.models.user import RegisterUserRequest, LoginUserRequest
from app.models.token import InspectTokenRequest
from app.services.session_service import create_session, revoke_session, revoke_all_sessions_for_user
from app.services.token_service import (
    inspect_jwt_without_verifying,
    create_access_token,
    create_refresh_token,
    rotate_refresh_token,
    revoke_refresh_token,
    revoke_all_refresh_tokens_for_user,
)
from app.services.user_service import find_user_by_id, mark_all_tokens_revoked
from app.core.cookies import (
    set_session_cookie, clear_session_cookie,
    set_google_state_cookie, clear_google_state_cookie,
    set_refresh_cookie, clear_refresh_cookie,
    set_csrf_cookie, clear_csrf_cookie,
)
from app.core.dependencies import get_current_user, get_current_user_from_access_token, verify_csrf_token
from app.core.log_helpers import short
from app.core.rate_limit import rate_limit

from app.core.config import (
    SESSION_COOKIE_NAME, GOOGLE_STATE_COOKIE_NAME, FRONTEND_URL, REFRESH_COOKIE_NAME, CSRF_COOKIE_NAME,
)

from fastapi.responses import RedirectResponse

from app.services.google_auth import (
    save_google_login_request, build_google_login_url,
    take_google_login_request, exchange_code_for_tokens,
    verify_google_id_token,
)
# All routes in this file start with /auth and are grouped under "Auth" in /docs
router = APIRouter(prefix="/auth", tags=["Auth"])


def redirect_to_frontend_login(error_message: str):
    """Send the browser back to the React login page with an error message in the URL."""
    login_url = f"{FRONTEND_URL}/login?{urlencode({'error': error_message})}"
    response = RedirectResponse(url=login_url, status_code=302)
    clear_google_state_cookie(response)  # login attempt is over -> remove leftover state
    return response

# POST /auth/register
@router.post("/register", dependencies=[Depends(rate_limit("register", max_requests=5, window_seconds=60))])
async def register_user(user_data: RegisterUserRequest):
    email = user_data.email.lower()  # "Abhik@Mail.com" and "abhik@mail.com" = same user

    # 1. Stop if the email is already registered
    existing_user = await find_user_by_email(email)
    if existing_user:
        return error_response(
            message="Conflict: an account with this email already exists",
            status_code=409,
        )

    # 2. Hash the password (never store plain text)
    password_hash = hash_password(user_data.password)

    # 3. Save the user
    try:
        new_user = await create_local_user(user_data.name, email, password_hash)
    except DuplicateKeyError:
        # Two requests with same email at the same moment -> unique index catches it
        return error_response(
            message="Conflict: an account with this email already exists",
            status_code=409,
        )

    # 4. Reply 201 Created with safe user data
    return success_response(
        message="User registered successfully",
        data=to_public_user(new_user),
        status_code=201,
    )

# POST /auth/login
@router.post("/login", dependencies=[Depends(rate_limit("login", max_requests=5, window_seconds=60))])
async def login_user(login_data: LoginUserRequest):
    email = login_data.email.lower()

    # Same message for "no user" and "wrong password"
    # -> attacker can't find out which emails are registered
    invalid_credentials_message = "Unauthorized: invalid email or password"

    # 1. Find the user
    user = await find_user_by_email(email)
    if not user:
        return error_response(message=invalid_credentials_message, status_code=401)

    # 2. Google-only accounts have no password (password_hash is None)
    if not user.get("password_hash"):
        return error_response(message=invalid_credentials_message, status_code=401)

    # 3. Compare typed password with stored hash
    if not verify_password(login_data.password, user["password_hash"]):
        return error_response(message=invalid_credentials_message, status_code=401)

    # 4. Account blocked by admin?
    if not user.get("is_active", True):
        return error_response(
            message="Forbidden: your account is disabled",
            status_code=403,
        )

    # 5. Create a session in MongoDB
    session_id = await create_session(user["_id"])


    # 6. Phase 4: also create a refresh token (React uses it to get JWT access tokens)
    print(f"\n[JWT 3] password login OK for {user['email']} -> issuing refresh token")
    refresh_token = await create_refresh_token(user["_id"])

    # 7. Build the response and attach the session cookie + refresh cookie
    response = success_response(
        message="Login successful",
        data=to_public_user(user),
    )
    set_session_cookie(response, session_id)
    set_refresh_cookie(response, refresh_token)
    set_csrf_cookie(response, generate_csrf_token())  # Step 5.3: new CSRF token per login
    return response

# GET /auth/me  -> who is logged in right now?
@router.get("/me")
async def get_logged_in_user(current_user: dict = Depends(get_current_user)):
    return success_response(
        message="Authenticated user fetched successfully",
        data=to_public_user(current_user),
    )

# POST /auth/logout
@router.post("/logout", dependencies=[Depends(verify_csrf_token)])
async def logout_user(request: Request):
    # 1. Read the session cookie (may be missing if already logged out)
    session_id = request.cookies.get(SESSION_COOKIE_NAME)

    # 2. Revoke it in MongoDB -> even a stolen copy of the cookie stops working
    if session_id:
        await revoke_session(session_id)

    # 3. Phase 4: revoke the refresh token too (no new access tokens after logout)
    refresh_token = request.cookies.get(REFRESH_COOKIE_NAME)
    if refresh_token:
        await revoke_refresh_token(refresh_token)

    # 4. Tell the browser to delete the cookies
    response = success_response(message="Logged out successfully")
    clear_session_cookie(response)
    clear_refresh_cookie(response)
    clear_csrf_cookie(response)
    return response

# GET /auth/google  -> start Google Sign-In
@router.get("/google")
async def start_google_login():
    print("\n========== [GOOGLE LOGIN] STEP A: GET /auth/google ==========")

    # 1. Create the one-time security values
    state = generate_state()
    nonce = generate_nonce()
    code_verifier = generate_code_verifier()
    code_challenge = create_code_challenge(code_verifier)
    print(f"[A1] created state          = {short(state)}")
    print(f"[A1] created nonce          = {short(nonce)}")
    print(f"[A1] created code_verifier  = {short(code_verifier)}  (stays on server)")
    print(f"[A1] created code_challenge = {short(code_challenge)}  (= SHA256 of verifier, goes to Google)")

    # 2. Keep the secrets on the server (needed in the callback)
    await save_google_login_request(state, nonce, code_verifier)
    print("[A2] saved nonce + code_verifier in MongoDB 'google_login_requests' (key = state, expires in 10 min)")

    # 3. Send the browser to Google + remember state in this browser
    google_login_url = build_google_login_url(state, nonce, code_challenge)
    response = RedirectResponse(url=google_login_url, status_code=302)
    set_google_state_cookie(response, state)
    print("[A3] set cookie 'google_oauth_state' in browser (same value as state)")
    print(f"[A4] 302 redirect -> {google_login_url[:70]}...")
    print("[A4] now the user logs in on Google's page ... waiting for callback")
    return response

# GET /auth/google/callback  -> Google sends the user back here
@router.get("/google/callback")
async def handle_google_callback(
    request: Request,
    code: str | None = None,    # from URL: ?code=...
    state: str | None = None,   # from URL: ?state=...
    error: str | None = None,   # from URL: ?error=access_denied (user clicked Cancel)
):
    print("\n========== [GOOGLE LOGIN] STEP B: GET /auth/google/callback ==========")
    print(f"[B1] Google redirected back with: code={short(code)}  state={short(state)}  error={error}")

    # 1. User cancelled or Google reported a problem
    if error:
        print(f"[B1] FAILED -> Google returned error '{error}' -> redirect to /login")
        return redirect_to_frontend_login("Google login was cancelled or failed")

    # 2. Both values are required
    if not code or not state:
        print("[B1] FAILED -> code or state missing -> redirect to /login")
        return redirect_to_frontend_login("Invalid Google login response, please try again")

    # 3. CSRF check: the state must match the one saved in THIS browser
    state_from_cookie = request.cookies.get(GOOGLE_STATE_COOKIE_NAME)
    print(f"[B2] state check: url={short(state)}  cookie={short(state_from_cookie)}  match={state_from_cookie == state}")
    if not state_from_cookie or state_from_cookie != state:
        print("[B2] FAILED -> state mismatch / cookie missing (CSRF blocked) -> redirect to /login")
        return redirect_to_frontend_login("Login was not started from this browser, please try again")

    # 4. Load the saved nonce + code_verifier (and delete them so they can't be reused)
    google_login_request = await take_google_login_request(state)
    if not google_login_request:
        print("[B3] FAILED -> no saved request in MongoDB (expired or already used) -> redirect to /login")
        return redirect_to_frontend_login("Login request expired, please try again")
    print(f"[B3] found saved request in MongoDB and DELETED it (one-time use): "
          f"nonce={short(google_login_request['nonce'])}  code_verifier={short(google_login_request['code_verifier'])}")

    # 5. Exchange the one-time code for tokens (server-to-server, browser never sees this)
    print("[B4] POST https://oauth2.googleapis.com/token  (code + code_verifier + client_id + client_secret)")
    tokens = await exchange_code_for_tokens(code, google_login_request["code_verifier"])
    if not tokens:
        print("[B4] FAILED -> Google refused the token exchange -> redirect to /login")
        return redirect_to_frontend_login("Could not complete Google login, please try again")
    print(f"[B5] Google returned tokens: keys={list(tokens.keys())}")

    # Phase 4.1: look INSIDE Google's ID token (a JWT) before verifying it
    google_jwt = inspect_jwt_without_verifying(tokens["id_token"])
    print("[JWT 1] Google ID token = HEADER.PAYLOAD.SIGNATURE (decoded, NOT verified yet):")
    print(f"[JWT 1]   header : alg={google_jwt['header'].get('alg')}  kid={short(google_jwt['header'].get('kid'))}  typ={google_jwt['header'].get('typ')}")
    print(f"[JWT 1]   payload: iss={google_jwt['payload'].get('iss')}  sub={google_jwt['payload'].get('sub')}  "
          f"email={google_jwt['payload'].get('email')}  exp={google_jwt['payload'].get('exp')}")
    print(f"[JWT 1]   signature: {google_jwt['signature_preview']}  (checked in B6 with Google's PUBLIC key)")

    # 6. Verify the ID token before trusting anything inside it
    try:
        claims = verify_google_id_token(tokens["id_token"], google_login_request["nonce"])
    except ValueError as error:
        print(f"[B6] FAILED -> ID token rejected: {error} -> redirect to /login")
        return redirect_to_frontend_login("Google identity could not be verified")
    print(f"[B6] ID token VERIFIED: sub={claims['sub']}  email={claims.get('email')}")

    # 7. Find the user by Google sub, link to an existing email account, or create a new one
    user, action = await find_or_create_google_user(claims)
    print(f"[B7] user {action.upper()}: id={user['_id']}  email={user['email']}")

    # 8. Block disabled accounts (same rule as /auth/login)
    if not user.get("is_active", True):
        print("[B7] FAILED -> account disabled -> redirect to /login")
        return redirect_to_frontend_login("Your account is disabled")

    # 9. Create OUR session (same as normal login) — Google's tokens are NOT our session
    session_id = await create_session(user["_id"])
    print(f"[B8] created our own session in MongoDB: session_id={short(session_id)}")

    # Phase 4: also create a refresh token (React uses it to get JWT access tokens)
    refresh_token = await create_refresh_token(user["_id"])

    # 10. Set the session cookie + refresh cookie and send the user to the dashboard
    response = RedirectResponse(url=f"{FRONTEND_URL}/dashboard", status_code=302)
    set_session_cookie(response, session_id)
    set_refresh_cookie(response, refresh_token)
    set_csrf_cookie(response, generate_csrf_token())  # Step 5.3
    clear_google_state_cookie(response)
    print(f"[B9] set 'session_id' cookie + cleared state cookie -> 302 redirect to {FRONTEND_URL}/dashboard")
    print("=====================================================================\n")
    return response


# =====================================================================
# PHASE 4 — JWT routes
# =====================================================================

# POST /auth/refresh  -> exchange the refresh cookie for a NEW access token (and a NEW refresh token)
@router.post(
    "/refresh",
    dependencies=[
        Depends(rate_limit("refresh", max_requests=30, window_seconds=60)),  # Step 5.4
        Depends(verify_csrf_token),                                           # Step 5.3
    ],
)
async def refresh_access_token(request: Request):
    print("\n========== [JWT 5] POST /auth/refresh ==========")

    # 1. The refresh token comes from the HttpOnly cookie (React can't read it, the browser sends it)
    refresh_token = request.cookies.get(REFRESH_COOKIE_NAME)
    print(f"[JWT 5] refresh cookie received: {short(refresh_token)}")
    if not refresh_token:
        print("[JWT 5] FAILED -> no refresh cookie -> 401")
        return error_response(message="Unauthorized: no refresh token, please log in", status_code=401)

    # 2. Use it ONCE: old token is marked used, a new one is created (rotation)
    try:
        user_id, new_refresh_token = await rotate_refresh_token(refresh_token)
    except ValueError as error:
        print(f"[JWT 5] FAILED -> {error} -> 401 + delete refresh cookie")
        response = error_response(message=f"Unauthorized: {error}", status_code=401)
        clear_refresh_cookie(response)
        return response

    # 3. Load the user and block disabled accounts
    user = await find_user_by_id(user_id)
    if not user or not user.get("is_active", True):
        print("[JWT 5] FAILED -> user missing or disabled -> 403")
        response = error_response(message="Forbidden: your account is disabled", status_code=403)
        clear_refresh_cookie(response)
        return response

    # 4. Create a fresh short-lived access token (JWT)
    access_token, expires_in = create_access_token(user)

    # 5. Access token -> response BODY (React keeps it in memory); refresh token -> new HttpOnly cookie
    response = success_response(
        message="Access token refreshed successfully",
        data={
            "access_token": access_token,
            "token_type": "Bearer",
            "expires_in": expires_in,
        },
    )
    set_refresh_cookie(response, new_refresh_token)
    print("[JWT 5] sent new access token (body) + new refresh token (cookie) -> 200")
    print("================================================\n")
    return response


# GET /auth/jwt/me  -> protected by the JWT access token (Authorization: Bearer ...)
@router.get("/jwt/me")
async def get_user_from_access_token(jwt_auth: dict = Depends(get_current_user_from_access_token)):
    user = jwt_auth["user"]
    claims = jwt_auth["claims"]
    print(f"[JWT 4] /auth/jwt/me -> 200 for {user['email']}")
    return success_response(
        message="Authenticated with JWT access token",
        data={
            "user": to_public_user(user),
            "token": {
                "sub": claims["sub"],
                "type": claims["type"],
                "issued_at": claims["iat"],          # seconds since 1970 (Unix time)
                "expires_at": claims["exp"],
            },
        },
    )


# POST /auth/jwt/decode  -> LEARNING TOOL: show what is inside any JWT (signature NOT checked)
@router.post("/jwt/decode")
async def decode_any_jwt(token_data: InspectTokenRequest):
    try:
        decoded = inspect_jwt_without_verifying(token_data.token)
    except ValueError as error:
        print(f"[JWT 1] decode FAILED -> {error} -> 400")
        return error_response(message=f"Bad Request: not a valid JWT ({error})", status_code=400)

    print(f"[JWT 1] decoded a JWT: header={decoded['header']}  payload keys={list(decoded['payload'].keys())}")
    return success_response(
        message="JWT decoded (WARNING: signature NOT verified - anyone can read a JWT, only the signature proves it is real)",
        data=decoded,
    )


# =====================================================================
# PHASE 5 — Production security routes
# =====================================================================

# GET /auth/csrf  -> Step 5.3: give the browser a CSRF cookie if it doesn't have one yet
@router.get("/csrf")
async def get_csrf_token(request: Request):
    response = success_response(message="CSRF token is ready (stored in the 'csrf_token' cookie)")
    if not request.cookies.get(CSRF_COOKIE_NAME):
        set_csrf_cookie(response, generate_csrf_token())
        print("[SECURITY 5.3] issued a new CSRF cookie")
    return response


# POST /auth/logout-all  -> Step 5.5: end the login on EVERY device (phone, laptop, ...)
@router.post("/logout-all", dependencies=[Depends(verify_csrf_token)])
async def logout_from_all_devices(current_user: dict = Depends(get_current_user)):
    print(f"\n========== [SECURITY 5.5] POST /auth/logout-all for {current_user['email']} ==========")

    # 1. Revoke every session + every refresh token of this user (all devices)
    sessions_revoked = await revoke_all_sessions_for_user(current_user["_id"])
    refresh_tokens_revoked = await revoke_all_refresh_tokens_for_user(current_user["_id"])

    # 2. Step 5.6: access tokens (JWT) can't be deleted -> mark "everything before now is invalid"
    await mark_all_tokens_revoked(current_user["_id"])

    # 3. Clear cookies in THIS browser
    response = success_response(
        message="Logged out from all devices successfully",
        data={
            "sessions_revoked": sessions_revoked,
            "refresh_tokens_revoked": refresh_tokens_revoked,
        },
    )
    clear_session_cookie(response)
    clear_refresh_cookie(response)
    clear_csrf_cookie(response)
    print("[SECURITY 5.5] cookies cleared in this browser -> 200")
    return response
