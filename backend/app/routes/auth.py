from fastapi import APIRouter
from pymongo.errors import DuplicateKeyError

from app.core.response import success_response, error_response
from app.services.user_service import (
    find_user_by_email,
    create_local_user,
    to_public_user,
)
from app.core.security import hash_password, verify_password
from app.models.user import RegisterUserRequest, LoginUserRequest

# All routes in this file start with /auth and are grouped under "Auth" in /docs
router = APIRouter(prefix="/auth", tags=["Auth"])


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

    # 5. Success (no session/cookie yet -> added in Phase 2)
    return success_response(
        message="Login successful",
        data=to_public_user(user),
    )

# POST /auth/logout
@router.post("/logout")
async def logout_user():
    # TODO (Phase 2):
    #   1. Read session_id from the cookie
    #   2. Mark that session as revoked in MongoDB
    #   3. Delete the cookie from the browser
    return success_response(message="Logged out successfully")