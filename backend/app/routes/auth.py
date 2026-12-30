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
)
from app.models.user import RegisterUserRequest, LoginUserRequest
from app.services.session_service import create_session, revoke_session
from app.core.cookies import set_session_cookie, clear_session_cookie, set_google_state_cookie, clear_google_state_cookie
from app.core.dependencies import get_current_user

from app.core.config import SESSION_COOKIE_NAME, GOOGLE_STATE_COOKIE_NAME, FRONTEND_URL

from fastapi.responses import RedirectResponse

from app.services.google_auth import (
    save_google_login_request, build_google_login_url,
    take_google_login_request, exchange_code_for_tokens,
    verify_google_id_token,
)
# All routes in this file start with /auth and are grouped under "Auth" in /docs
router = APIRouter(prefix="/auth", tags=["Auth"])


def short(value: str | None) -> str:
    """LOG HELPER: show only the first 12 characters of a secret value."""
    if not value:
        return str(value)
    return value[:12] + "..."

def redirect_to_frontend_login(error_message: str):
    """Send the browser back to the React login page with an error message in the URL."""
    login_url = f"{FRONTEND_URL}/login?{urlencode({'error': error_message})}"
    response = RedirectResponse(url=login_url, status_code=302)
    clear_google_state_cookie(response)  # login attempt is over -> remove leftover state
    return response

# POST /auth/register
@router.post("/register")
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
@router.post("/login")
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


    # 6. Build the response and attach the session cookie to it
    response = success_response(
        message="Login successful",
        data=to_public_user(user),
    )
    set_session_cookie(response, session_id)
    return response

# GET /auth/me  -> who is logged in right now?
@router.get("/me")
async def get_logged_in_user(current_user: dict = Depends(get_current_user)):
    return success_response(
        message="Authenticated user fetched successfully",
        data=to_public_user(current_user),
    )

# POST /auth/logout
@router.post("/logout")
async def logout_user(request: Request):
    # 1. Read the session cookie (may be missing if already logged out)
    session_id = request.cookies.get(SESSION_COOKIE_NAME)

    # 2. Revoke it in MongoDB -> even a stolen copy of the cookie stops working
    if session_id:
        await revoke_session(session_id)

    # 3. Tell the browser to delete the cookie
    response = success_response(message="Logged out successfully")
    clear_session_cookie(response)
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

    # 10. Set the session cookie and send the user to the dashboard
    response = RedirectResponse(url=f"{FRONTEND_URL}/dashboard", status_code=302)
    set_session_cookie(response, session_id)
    clear_google_state_cookie(response)
    print(f"[B9] set 'session_id' cookie + cleared state cookie -> 302 redirect to {FRONTEND_URL}/dashboard")
    print("=====================================================================\n")
    return response
