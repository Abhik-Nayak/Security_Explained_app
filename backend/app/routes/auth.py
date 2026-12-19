from fastapi import APIRouter
from pymongo.errors import DuplicateKeyError

from app.core.response import success_response, error_response
from app.core.security import hash_password
from app.models.user import RegisterUserRequest
from app.services.user_service import (
    find_user_by_email,
    create_local_user,
    to_public_user,
)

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
