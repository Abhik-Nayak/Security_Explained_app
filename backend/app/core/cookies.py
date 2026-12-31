from fastapi.responses import Response

from app.core.config import (
    SESSION_COOKIE_NAME,
    SESSION_EXPIRE_MINUTES,
    COOKIE_SECURE,
    COOKIE_SAMESITE,
    GOOGLE_STATE_COOKIE_NAME,
    GOOGLE_LOGIN_EXPIRE_MINUTES,
    REFRESH_COOKIE_NAME,
    REFRESH_TOKEN_EXPIRE_DAYS,
    CSRF_COOKIE_NAME,
)


def set_session_cookie(response: Response, session_id: str):
    """Attach the session ID to the response as a secure cookie."""
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_id,
        httponly=True,  # JavaScript cannot read it
        secure=COOKIE_SECURE,  # sent only over HTTPS (when true)
        samesite=COOKIE_SAMESITE,  # lax: not sent on cross-site POST requests (Step 5.2)
        max_age=SESSION_EXPIRE_MINUTES * 60,  # seconds; browser deletes it after this
        path="/",  # sent to every route of our API
    )


def clear_session_cookie(response: Response):
    """Tell the browser to delete the session cookie (used in logout, Step 2.5)."""
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        path="/",
    )

def set_google_state_cookie(response: Response, state: str):
    """Remember the OAuth state in THIS browser (checked in the callback)."""
    response.set_cookie(
        key=GOOGLE_STATE_COOKIE_NAME,
        value=state,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",  # MUST stay lax: Google redirects back from another site (strict would drop this cookie -> 403)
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
        samesite=COOKIE_SAMESITE,
        max_age=REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,  # days -> seconds
        path="/auth",  # sent only to /auth/... (refresh + logout need it)
    )


def clear_refresh_cookie(response: Response):
    """Delete the refresh token cookie (logout / invalid refresh token)."""
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        path="/auth",
    )


# ---------- Step 5.3: CSRF double-submit cookie ----------

def set_csrf_cookie(response: Response, csrf_token: str):
    """CSRF token cookie. NOT HttpOnly on purpose: React must READ it and copy it into a header."""
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,  # JavaScript on OUR site reads it (other sites can't read our cookies)
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        max_age=REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,  # lives as long as the login
        path="/",
    )


def clear_csrf_cookie(response: Response):
    """Delete the CSRF cookie (logout)."""
    response.delete_cookie(
        key=CSRF_COOKIE_NAME,
        httponly=False,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        path="/",
    )
