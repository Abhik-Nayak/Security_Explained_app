import base64
import hashlib
import hmac
import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import (
    JWT_SECRET,
    JWT_ALGORITHM,
    ACCESS_TOKEN_EXPIRE_MINUTES,
    REFRESH_TOKEN_EXPIRE_DAYS,
)
from app.core.log_helpers import short
from app.database.mongodb import get_refresh_tokens_collection


# =====================================================================
# STEP 4.1 — Look inside ANY JWT (NO signature check, for learning only)
# =====================================================================

def decode_base64url(text: str) -> bytes:
    """JWT parts are Base64URL without '=' padding -> add padding back, then decode."""
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def inspect_jwt_without_verifying(token: str) -> dict:
    """Split HEADER.PAYLOAD.SIGNATURE and decode header + payload. Raises ValueError if not a JWT.

    WARNING: this does NOT check the signature -> never trust these values for login.
    """
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("a JWT must have 3 parts separated by '.'")

    header_part, payload_part, signature_part = parts
    return {
        "header": json.loads(decode_base64url(header_part)),
        "payload": json.loads(decode_base64url(payload_part)),
        "signature_preview": signature_part[:16] + "...",
    }


# =====================================================================
# STEP 4.2 — Our own ACCESS TOKEN (JWT, short life, checked by signature)
# =====================================================================

def create_access_token(user: dict) -> tuple[str, int]:
    """Create a signed JWT for this user. Returns (token, expires_in_seconds)."""
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

    payload = {
        "sub": str(user["_id"]),     # subject = our user id
        "email": user["email"],
        "name": user["name"],
        "type": "access",            # so a different kind of token can't be used here
        "iat": now,                  # issued at
        "exp": expires_at,           # expires at
        "jti": uuid.uuid4().hex,     # unique id of this token
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

    print(f"[JWT 2] created ACCESS TOKEN for {user['email']}: {short(token)}  "
          f"(alg={JWT_ALGORITHM}, expires in {ACCESS_TOKEN_EXPIRE_MINUTES} min)")
    return token, ACCESS_TOKEN_EXPIRE_MINUTES * 60


def verify_access_token(token: str) -> dict:
    """Check signature + exp + type. Returns the claims, or raises ValueError with the reason."""
    try:
        claims = jwt.decode(
            token,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM],                           # never accept "none" or others
            options={"require": ["sub", "exp", "iat", "type"]},  # these claims must exist
        )
    except jwt.ExpiredSignatureError:
        raise ValueError("access token has expired")
    except jwt.InvalidSignatureError:
        raise ValueError("access token signature is invalid (token was changed or not ours)")
    except jwt.InvalidTokenError as error:
        raise ValueError(f"access token is invalid: {error}")

    if claims.get("type") != "access":
        raise ValueError("this is not an access token")

    return claims


# =====================================================================
# STEP 4.3 — REFRESH TOKEN (random, long life, stored HASHED in MongoDB)
# =====================================================================

def hash_refresh_token(refresh_token: str) -> str:
    """Hash before storing (a DB leak must not give usable refresh tokens)."""
    return hmac.new(
        JWT_SECRET.encode("utf-8"),
        refresh_token.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


async def create_refresh_token(user_id) -> str:
    """Create a random refresh token, save its HASH in MongoDB, return the RAW token (for the cookie)."""
    refresh_tokens = get_refresh_tokens_collection()

    refresh_token = secrets.token_urlsafe(48)
    now = datetime.now(timezone.utc)
    await refresh_tokens.insert_one({
        "user_id": user_id,
        "token_hash": hash_refresh_token(refresh_token),
        "created_at": now,
        "expires_at": now + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
        "revoked": False,
    })

    print(f"[JWT 3] created REFRESH TOKEN {short(refresh_token)} -> saved its HASH in MongoDB 'refresh_tokens' "
          f"(expires in {REFRESH_TOKEN_EXPIRE_DAYS} days)")
    return refresh_token


# =====================================================================
# STEP 4.5 — ROTATE the refresh token (old one dies, new one is issued)
# =====================================================================

async def rotate_refresh_token(old_refresh_token: str):
    """Use a refresh token ONCE. Returns (user_id, new_refresh_token) or raises ValueError."""
    refresh_tokens = get_refresh_tokens_collection()
    token_hash = hash_refresh_token(old_refresh_token)
    now = datetime.now(timezone.utc)

    # 1. Atomically "claim" the token: only a valid, unused token can be marked as used
    saved_token = await refresh_tokens.find_one_and_update(
        {"token_hash": token_hash, "revoked": False, "expires_at": {"$gt": now}},
        {"$set": {"revoked": True, "revoked_at": now, "revoked_reason": "rotated"}},
    )

    if not saved_token:
        # 2. Why did it fail? If it was ALREADY rotated -> someone is reusing an old token (theft!)
        old_token = await refresh_tokens.find_one({"token_hash": token_hash})
        if old_token and old_token.get("revoked_reason") == "rotated":
            await refresh_tokens.update_many(
                {"user_id": old_token["user_id"], "revoked": False},
                {"$set": {"revoked": True, "revoked_at": now, "revoked_reason": "reuse_detected"}},
            )
            print("[JWT 5] ALERT: an already-used refresh token was sent again -> "
                  "possible theft -> revoked ALL refresh tokens of this user")
            raise ValueError("refresh token was already used, please log in again")

        print("[JWT 5] refresh token not found / expired / logged out")
        raise ValueError("refresh token is invalid or expired, please log in again")

    print(f"[JWT 5] old refresh token {short(old_refresh_token)} marked as USED (rotated)")

    # 3. Issue a brand new refresh token for the same user
    new_refresh_token = await create_refresh_token(saved_token["user_id"])
    return saved_token["user_id"], new_refresh_token


# =====================================================================
# Logout — revoke the refresh token
# =====================================================================

async def revoke_refresh_token(refresh_token: str):
    """Mark the refresh token as revoked so it can never be used again."""
    refresh_tokens = get_refresh_tokens_collection()
    await refresh_tokens.update_one(
        {"token_hash": hash_refresh_token(refresh_token), "revoked": False},
        {"$set": {"revoked": True, "revoked_at": datetime.now(timezone.utc), "revoked_reason": "logout"}},
    )
    print(f"[JWT 6] logout -> refresh token {short(refresh_token)} REVOKED in MongoDB")


# Step 5.5 — "logout from all devices"
async def revoke_all_refresh_tokens_for_user(user_id) -> int:
    """Revoke EVERY active refresh token of this user. Returns how many were revoked."""
    refresh_tokens = get_refresh_tokens_collection()
    result = await refresh_tokens.update_many(
        {"user_id": user_id, "revoked": False},
        {"$set": {"revoked": True, "revoked_at": datetime.now(timezone.utc), "revoked_reason": "logout_all"}},
    )
    print(f"[SECURITY 5.5] revoked {result.modified_count} refresh token(s) for user {user_id}")
    return result.modified_count
