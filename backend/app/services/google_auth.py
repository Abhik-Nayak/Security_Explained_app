from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
import jwt

from app.core.config import GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REDIRECT_URI, GOOGLE_LOGIN_EXPIRE_MINUTES
from app.database.mongodb import get_google_login_requests_collection

GOOGLE_AUTHORIZATION_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_PUBLIC_KEYS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ["https://accounts.google.com", "accounts.google.com"]

# Downloads Google's public keys once and caches them (keys rotate every few weeks)
google_public_keys = jwt.PyJWKClient(GOOGLE_PUBLIC_KEYS_URL)

async def save_google_login_request(state: str, nonce: str, code_verifier: str):
    """Store nonce + code_verifier on the server until Google redirects back."""
    google_requests = get_google_login_requests_collection()
    now = datetime.now(timezone.utc)
    await google_requests.insert_one({
        "state": state,
        "nonce": nonce,
        "code_verifier": code_verifier,
        "created_at": now,
        "expires_at": now + timedelta(minutes=GOOGLE_LOGIN_EXPIRE_MINUTES),
    })

async def take_google_login_request(state: str):
    """Find the saved login request by state and DELETE it (one-time use). None if missing/expired."""
    google_requests = get_google_login_requests_collection()
    return await google_requests.find_one_and_delete({
        "state": state,
        "expires_at": {"$gt": datetime.now(timezone.utc)},  # not older than 10 min
    })

def build_google_login_url(state: str, nonce: str, code_challenge: str) -> str:
    """Build the Google sign-in URL with all required OAuth/OIDC parameters."""
    params = {
        "client_id": GOOGLE_CLIENT_ID,          # which app is asking
        "redirect_uri": GOOGLE_REDIRECT_URI,    # where Google sends the user back
        "response_type": "code",                # Authorization Code Flow
        "scope": "openid email profile",        # openid = OIDC -> we get an ID token
        "state": state,                         # CSRF protection (checked in 3.4)
        "nonce": nonce,                         # replay protection (checked in 3.6)
        "code_challenge": code_challenge,       # PKCE (verifier sent in 3.5)
        "code_challenge_method": "S256",        # challenge = SHA-256 of verifier
        "prompt": "select_account",             # always show account picker (handy for testing)
    }
    return f"{GOOGLE_AUTHORIZATION_URL}?{urlencode(params)}"

async def exchange_code_for_tokens(code: str, code_verifier: str):
    """Send the code + PKCE verifier to Google. Returns the token dict, or None on failure."""
    form_data = {
        "code": code,
        "client_id": GOOGLE_CLIENT_ID,
        "client_secret": GOOGLE_CLIENT_SECRET,   # only the backend knows this
        "redirect_uri": GOOGLE_REDIRECT_URI,     # must match the one used in step 3.3
        "grant_type": "authorization_code",
        "code_verifier": code_verifier,          # PKCE proof
    }

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            google_response = await client.post(GOOGLE_TOKEN_URL, data=form_data)
    except httpx.HTTPError as error:
        print(f"Could not reach Google token endpoint: {error}")
        return None

    print(f"[B4] Google token endpoint answered HTTP {google_response.status_code}")
    if google_response.status_code != 200:
        print(f"Google token exchange failed: {google_response.text}")
        return None

    return google_response.json()

def verify_google_id_token(id_token: str, expected_nonce: str) -> dict:
    """Verify Google's ID token and return its claims. Raises ValueError if anything is wrong."""
    try:
        # 1. Pick the right Google public key (the token header says which one: "kid")
        signing_key = google_public_keys.get_signing_key_from_jwt(id_token)

        # 2. Check signature + aud + exp in one call
        claims = jwt.decode(
            id_token,
            signing_key.key,
            algorithms=["RS256"],        # only accept Google's algorithm
            audience=GOOGLE_CLIENT_ID,   # token must be made for OUR app
            leeway=10,                   # allow 10 s clock difference
        )
    except jwt.ExpiredSignatureError:
        raise ValueError("ID token has expired")
    except jwt.InvalidAudienceError:
        raise ValueError("ID token was not issued for this app (wrong aud)")
    except (jwt.InvalidTokenError, jwt.PyJWKClientError) as error:
        raise ValueError(f"ID token is invalid: {error}")

    # 3. Issuer must be Google
    if claims.get("iss") not in GOOGLE_ISSUERS:
        raise ValueError("ID token was not issued by Google (wrong iss)")

    # 4. Nonce must match the one we saved before redirecting to Google
    if claims.get("nonce") != expected_nonce:
        raise ValueError("ID token nonce does not match (possible replay)")

    # 5. Only trust verified emails
    if not claims.get("email_verified"):
        raise ValueError("Google email is not verified")

    return claims