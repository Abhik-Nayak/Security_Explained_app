from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core import config
from app.core.error_handlers import handle_validation_error, handle_http_error, handle_unexpected_error
from app.core.response import success_response, error_response
from app.database.mongodb import (
    database,
    ping_database,
    close_database_connection,
    create_database_indexes,
    cleanup_expired_auth_data,
)
from app.routes.auth import router as auth_router
from app.routes.admin import router as admin_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ---- runs ONCE when the server starts ----
    is_connected = await ping_database()
    if not is_connected:
        raise RuntimeError("Cannot connect to MongoDB. Check MONGODB_URI in .env")
    print(f"Connected to MongoDB database: {database.name}")

    # Create all indexes (users, sessions, google_login_requests, refresh_tokens)
    await create_database_indexes()

    # Step 5.6: remove anything already expired
    await cleanup_expired_auth_data()

    yield  # the app runs and handles requests here

    # ---- runs ONCE when the server stops ----
    await close_database_connection()
    print("MongoDB connection closed")


# Create the FastAPI application
app = FastAPI(
    title="Authentication System API",
    description="Learning auth: sessions, Google OIDC, JWT",
    version="1.0.0",
    lifespan=lifespan,
)

# Step 5.1 — CORS: which websites (origins) may call this API from the browser
app.add_middleware(
    CORSMiddleware,
    allow_origins=[config.FRONTEND_URL],        # ONLY our React app (never "*" with cookies)
    allow_credentials=True,                     # allow cookies (session + refresh token)
    allow_methods=["GET", "POST"],              # the only methods our API uses
    allow_headers=["Content-Type", "Authorization", config.CSRF_HEADER_NAME],
)
print(f"[SECURITY 5.1] CORS enabled -> only {config.FRONTEND_URL} may call this API from a browser")

# Step 5.2 — show the active cookie settings
print(f"[SECURITY 5.2] cookies -> HttpOnly=True  Secure={config.COOKIE_SECURE}  SameSite={config.COOKIE_SAMESITE}")
if not config.COOKIE_SECURE:
    print("[SECURITY 5.2] WARNING: Secure=False -> OK for localhost (http), MUST be true in production (https)")

app.include_router(auth_router)   # all /auth routes are in routes/auth.py
app.include_router(admin_router)  # /admin routes (database viewer) are in routes/admin.py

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
