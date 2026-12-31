from datetime import datetime

from bson import ObjectId
from fastapi import APIRouter, Depends, Request

from app.core.config import SESSION_COOKIE_NAME
from app.core.dependencies import get_current_user, verify_csrf_token
from app.core.log_helpers import short
from app.core.response import success_response
from app.core.security import hash_session_id
from app.database.mongodb import (
    get_google_login_requests_collection,
    get_refresh_tokens_collection,
    get_sessions_collection,
    get_users_collection,
)

# Separate feature (not part of /auth): a read-only "database viewer" for learning.
# For now EVERY logged-in user counts as admin (no role column yet).
router = APIRouter(prefix="/admin", tags=["Admin - Database viewer"])

MAX_ROWS_PER_TABLE = 100  # newest first, so the page stays fast

# Secret-like values are shown only as a short preview (first 12 chars + "...")
SECRET_FIELDS = {"password_hash", "session_id_hash", "token_hash", "state", "nonce", "code_verifier"}

# What each collection is for (shown in the UI)
TABLES = [
    {
        "name": "users",
        "get_collection": get_users_collection,
        "description": "One row per account. Local users have a bcrypt password_hash, Google users have auth_providers.provider_user_id (Google 'sub').",
        "used_in": "Phase 1 (register/login), Phase 3 (Google link/create), Phase 5 (tokens_revoked_at)",
    },
    {
        "name": "sessions",
        "get_collection": get_sessions_collection,
        "description": "One row per login (per browser). The browser cookie holds the RAW session ID, the DB holds only its HMAC hash.",
        "used_in": "Phase 2 (session cookie), Phase 5 (logout all devices)",
    },
    {
        "name": "refresh_tokens",
        "get_collection": get_refresh_tokens_collection,
        "description": "Long-lived refresh tokens (hashed). Each /auth/refresh revokes the old row ('rotated') and inserts a new one.",
        "used_in": "Phase 4 (JWT refresh + rotation + reuse detection)",
    },
    {
        "name": "google_login_requests",
        "get_collection": get_google_login_requests_collection,
        "description": "Temporary rows for one Google login attempt (state, nonce, PKCE code_verifier). Deleted at the callback or after 10 minutes.",
        "used_in": "Phase 3 (Google Sign-In)",
    },
]


def to_json_value(value):
    """Convert MongoDB values (ObjectId, datetime, nested lists/dicts) into JSON-safe values."""
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, list):
        return [to_json_value(item) for item in value]
    if isinstance(value, dict):
        return {key: to_json_value(item) for key, item in value.items()}
    return value


def to_safe_row(document: dict) -> dict:
    """One MongoDB document -> one table row, with secret values shortened."""
    row = {}
    for key, value in document.items():
        if key in SECRET_FIELDS and isinstance(value, str):
            row[key] = short(value)
        else:
            row[key] = to_json_value(value)
    return row


async def read_indexes(collection) -> list:
    """List the indexes of a collection in a simple form (fields, unique, TTL)."""
    index_info = await collection.index_information()
    indexes = []
    for name, info in index_info.items():
        indexes.append({
            "name": name,
            "fields": [field for field, _direction in info["key"]],
            "unique": info.get("unique", False),
            "ttl_seconds": info.get("expireAfterSeconds"),  # None = not a TTL index
        })
    return indexes


async def read_table(table: dict, current_session_hash: str | None) -> dict:
    """Read one collection: row count, columns, indexes and the newest rows."""
    collection = table["get_collection"]()

    total_rows = await collection.count_documents({})
    documents = await collection.find({}).sort("_id", -1).limit(MAX_ROWS_PER_TABLE).to_list()

    rows = []
    columns = []
    for document in documents:
        # mark the session that belongs to THIS browser (compare before shortening the hash)
        is_current_session = table["name"] == "sessions" and document.get("session_id_hash") == current_session_hash
        row = to_safe_row(document)
        if is_current_session:
            row["_is_current_session"] = True
        rows.append(row)

        for key in document.keys():
            if key not in columns:
                columns.append(key)

    return {
        "name": table["name"],
        "description": table["description"],
        "used_in": table["used_in"],
        "total_rows": total_rows,
        "shown_rows": len(rows),
        "columns": columns,
        "indexes": await read_indexes(collection),
        "rows": rows,
    }


# GET /admin/tables  -> every auth collection with its rows (needs a logged-in session)
@router.get("/tables")
async def get_all_tables(request: Request, current_user: dict = Depends(get_current_user)):
    print(f"\n========== [ADMIN] GET /admin/tables by {current_user['email']} ==========")

    session_id = request.cookies.get(SESSION_COOKIE_NAME)
    current_session_hash = hash_session_id(session_id) if session_id else None

    tables = []
    for table in TABLES:
        table_data = await read_table(table, current_session_hash)
        print(f"[ADMIN] {table_data['name']}: {table_data['total_rows']} row(s)")
        tables.append(table_data)

    return success_response(
        message="Database tables loaded successfully",
        data={
            "current_user_id": str(current_user["_id"]),
            "max_rows_per_table": MAX_ROWS_PER_TABLE,
            "tables": tables,
        },
    )


# POST /admin/clear-all  -> delete EVERY row of ALL 4 auth tables (cannot be undone)
# POST (not GET) + CSRF check, because it changes data. Indexes stay, only rows are deleted.
@router.post("/clear-all", dependencies=[Depends(verify_csrf_token)])
async def clear_all_tables(current_user: dict = Depends(get_current_user)):
    print(f"\n========== [ADMIN] POST /admin/clear-all by {current_user['email']} ==========")

    deleted_counts = {}
    for table in TABLES:
        result = await table["get_collection"]().delete_many({})
        deleted_counts[table["name"]] = result.deleted_count
        print(f"[ADMIN] cleared '{table['name']}': deleted {result.deleted_count} row(s)")

    total_deleted = sum(deleted_counts.values())
    return success_response(
        message=f"Database cleared: {total_deleted} row(s) deleted",
        data={"deleted_counts": deleted_counts, "total_deleted": total_deleted},
    )
