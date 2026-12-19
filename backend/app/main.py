from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.core import config
from app.core.response import success_response, error_response
from app.models.user import RegisterUserRequest, LoginUserRequest
from app.core.security import hash_password, verify_password
from app.database.mongodb import database, ping_database, close_database_connection, get_users_collection
from app.routes.auth import router as auth_router
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.error_handlers import handle_validation_error, handle_http_error, handle_unexpected_error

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
