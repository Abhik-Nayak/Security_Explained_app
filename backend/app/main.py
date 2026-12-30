from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.core import config
from app.core.response import success_response, error_response
from app.models.user import RegisterUserRequest, LoginUserRequest
from app.core.security import hash_password, verify_password
from app.routes.auth import router as auth_router
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.database.mongodb import database, ping_database, close_database_connection, create_database_indexes

from app.core.error_handlers import handle_validation_error, handle_http_error, handle_unexpected_error

from app.core.security import generate_state, generate_nonce, generate_code_verifier, create_code_challenge

@asynccontextmanager
async def lifespan(app: FastAPI):
    # ---- runs ONCE when the server starts ----
    is_connected = await ping_database()
    if not is_connected:
        raise RuntimeError("Cannot connect to MongoDB. Check MONGODB_URI in .env")
    print(f"Connected to MongoDB database: {database.name}")

    # Create all indexes (users + sessions)
    await create_database_indexes()

    yield  # the app runs and handles requests here

    # ---- runs ONCE when the server stops ----
    await close_database_connection()
    print("MongoDB connection closed")

# Create the FastAPI application
app = FastAPI(
    title="Authentication System API",
    description="Learning auth: sessions, Google OIDC, JWT",
    version="1.0.0",
    lifespan=lifespan
)

app.include_router(auth_router)  # all /auth routes are in auth.py

# Global error handlers for validation errors, HTTP exceptions, and unexpected errors
app.add_exception_handler(RequestValidationError, handle_validation_error)
app.add_exception_handler(StarletteHTTPException, handle_http_error)
app.add_exception_handler(Exception, handle_unexpected_error)

# GET /  -> health check
@app.get("/")
def health_check():
    return success_response(message="Server is running")

# GET /db-check  -> confirm MongoDB is reachable right now
@app.get("/db-check")
async def check_database_connection():
    is_connected = await ping_database()
    if not is_connected:
        return error_response(message="Database is not reachable", status_code=503)
    return success_response(
        message="Database connected successfully",
        data={"database_name": database.name},
    )

# GET /test-pkce  -> temporary, to see the Google OAuth helper values (delete in 3.3)
@app.get("/test-pkce")
def test_pkce_helpers():
    code_verifier = generate_code_verifier()

    # Official example from the PKCE spec (RFC 7636) -> proves our function is correct
    rfc_verifier = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
    rfc_expected_challenge = "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"

    return success_response(
        message="PKCE helper test",
        data={
            "state": generate_state(),
            "nonce": generate_nonce(),
            "code_verifier": code_verifier,
            "code_challenge": create_code_challenge(code_verifier),
            "rfc_example_matches": create_code_challenge(rfc_verifier) == rfc_expected_challenge,
        },
    )