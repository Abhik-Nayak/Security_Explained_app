from fastapi.responses import Response

from app.core.config import (
    SESSION_COOKIE_NAME,
    SESSION_EXPIRE_MINUTES,
    COOKIE_SECURE,
    GOOGLE_STATE_COOKIE_NAME,
    GOOGLE_LOGIN_EXPIRE_MINUTES,
    REFRESH_COOKIE_NAME,
    REFRESH_TOKEN_EXPIRE_DAYS,
)


def set_session_cookie(response: Response, session_id: str):
    """Attach the session ID to the response as a secure cookie."""
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_id,
        httponly=True,  # JavaScript cannot read it
        secure=COOKIE_SECURE,  # sent only over HTTPS (when true)
        samesite="lax",  # not sent on cross-site POST requests
        max_age=SESSION_EXPIRE_MINUTES * 60,  # seconds; browser deletes it after this
        path="/",  # sent to every route of our API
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

def set_google_state_cookie(response: Response, state: str):
    """Remember the OAuth state in THIS browser (checked in the callback)."""
    response.set_cookie(
        key=GOOGLE_STATE_COOKIE_NAME,
        value=state,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",  # still sent when Google redirects back (top-level GET)
        max_age=GOOGLE_LOGIN_EXPIRE_MINUTES * 60,
        path="/auth/google",  # only sent to /auth/google/... routes
    )

def clear_google_state_cookie(response: Response):
    """Delete the state cookie after the callback (used in 3.4)."""
    response.delete_cookie(
        key=GOOGLE_STATE_COOKIE_NAME,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/auth/google",
    )



def set_refresh_cookie(response: Response, refresh_token: str):
    """Store the refresh token in an HttpOnly cookie (JavaScript can never read it)."""
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        max_age=REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,  # days -> seconds
        path="/auth",  # sent only to /auth/... (refresh + logout need it)
    )


def clear_refresh_cookie(response: Response):
    """Delete the refresh token cookie (logout / invalid refresh token)."""
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/auth",
    )
