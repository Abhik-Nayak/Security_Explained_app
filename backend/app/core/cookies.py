from fastapi.responses import Response

from app.core.config import SESSION_COOKIE_NAME, SESSION_EXPIRE_MINUTES, COOKIE_SECURE


def set_session_cookie(response: Response, session_id: str):
    """Attach the session ID to the response as a secure cookie."""
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_id,
        httponly=True,                         # JavaScript cannot read it
        secure=COOKIE_SECURE,                  # sent only over HTTPS (when true)
        samesite="lax",                        # not sent on cross-site POST requests
        max_age=SESSION_EXPIRE_MINUTES * 60,   # seconds; browser deletes it after this
        path="/",                              # sent to every route of our API
    )

def clear_session_cookie(response: Response):
    """Tell the browser to delete the session cookie (used in logout, Step 2.5)."""
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )