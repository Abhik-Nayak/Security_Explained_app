from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.core import config
from app.core.response import success_response, error_response
from app.models.user import RegisterUserRequest, LoginUserRequest
from app.core.security import hash_password, verify_password
from app.database.mongodb import database, ping_database, close_database_connection, get_users_collection
from app.routes.auth import router as auth_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # ---- runs ONCE when the server starts ----
    is_connected = await ping_database()
    if not is_connected:
        raise RuntimeError("Cannot connect to MongoDB. Check MONGODB_URI in .env")
    print(f"Connected to MongoDB database: {database.name}")

  # Make email unique at the database level (safe to run on every start)
    await get_users_collection().create_index("email", unique=True)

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


# GET /test-error  -> temporary (delete later)
@app.get("/test-error")
def test_forbidden_error():
    return error_response(
        message="Forbidden: you are not authorized to access this resource",
        status_code=403,
    )

# GET /config-check  -> temporary (delete later)
@app.get("/config-check")
def check_config_loaded():
    return success_response(
        message="Config loaded successfully",
        data={
            "mongodb_uri_loaded": bool(config.MONGODB_URI),
            "frontend_url": config.FRONTEND_URL,
            "session_expire_minutes": config.SESSION_EXPIRE_MINUTES,
            "session_secret_loaded": bool(config.SESSION_SECRET),
        },
    )

# POST /test-register-schema  -> temporary, to see Pydantic validation (delete later)
@app.post("/test-register-schema")
def test_register_schema(user_data: RegisterUserRequest):
    return success_response(
        message="Request body is valid",
        data={
            "name": user_data.name,
            "email": user_data.email,
            "password_length": len(user_data.password),  # never echo the password
        },
    )

# GET /test-hash  -> temporary, to see how hashing works (delete later)
@app.get("/test-hash")
def test_password_hashing(password: str = "StrongPass123"):
    first_hash = hash_password(password)
    second_hash = hash_password(password)
    return success_response(
        message="Password hashing test",
        data={
            "first_hash": first_hash,
            "second_hash": second_hash,
            "hashes_are_same": first_hash == second_hash,
            "correct_password_matches": verify_password(password, first_hash),
            "correct_password_matches2": verify_password(password, second_hash),
            "wrong_password_matches": verify_password("WrongPass999", first_hash),
        },
    )