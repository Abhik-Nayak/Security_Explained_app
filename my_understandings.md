# My Understandings

Notes on how things work internally, written while building this project.

---

## 1. Full Round Trip of the Session After Login

**Key idea:** `SESSION_COOKIE_NAME = "session_id"` (in `app/core/config.py`) is just the cookie's **name**.
The **same name** is used to **write** the cookie (login) and to **read** it back (`get_current_user`).

```text
① LOGIN — backend WRITES the cookie
───────────────────────────────────────────────────────────
routes/auth.py      session_id = "xYz123..."        (random value)
core/cookies.py     response.set_cookie(key=SESSION_COOKIE_NAME, value=session_id)
                                         └─ "session_id"
HTTP response header sent to browser:
    Set-Cookie: session_id=xYz123...; HttpOnly; Path=/; SameSite=lax
                └─ name ─┘ └ value ┘

② BROWSER STORES IT  (DevTools → Application → Cookies)
───────────────────────────────────────────────────────────
    Name: session_id     Value: xYz123...     Domain: localhost

③ NEXT REQUEST — browser SENDS it automatically
───────────────────────────────────────────────────────────
authService.ts      fetch("/auth/me", { credentials: "include" })
                    (React never touches the cookie, it can't: HttpOnly)
HTTP request header added BY THE BROWSER:
    GET /auth/me
    Cookie: session_id=xYz123...
        │
Vite proxy (5173) forwards the request + its Cookie header to FastAPI (8000)

④ BACKEND READS IT
───────────────────────────────────────────────────────────
FastAPI/Starlette parses the "Cookie" header into a dict:
    request.cookies == {"session_id": "xYz123..."}

core/dependencies.py
    session_id = request.cookies.get(SESSION_COOKIE_NAME)
                                     └─ "session_id"  → returns "xYz123..."
        │
        ▼
hash it → find in MongoDB → valid? → return user   (else 401)
```

### Line by line (`get_current_user`)
- **`request`** – the incoming HTTP request; FastAPI fills it in because of `request: Request`.
- **`request.cookies`** – a Python **dict** FastAPI builds from the browser's `Cookie:` header.
- **`.get(SESSION_COOKIE_NAME)`** – normal dict lookup = `request.cookies.get("session_id")` → value, or `None` if missing (→ 401).
- **Why a config variable?** Rename the cookie in one place → write and read always stay in sync.

### See it yourself
1. Log in at http://localhost:5173.
2. DevTools → **Network** → `login` request → **Response Headers** → `Set-Cookie: session_id=...` (created).
3. DevTools → **Network** → `me` request → **Request Headers** → `Cookie: session_id=...` (sent back).

---

## 2. Full Google Login Cycle (Phase 3)

**Key idea:** Google only **proves who the user is**. After that, our backend creates **its own session**
(same as Section 1) — Google's tokens are never used as our session.

### The 4 security values (Step 3.2)
| Value | Real world | Blocks | Checked in |
|---|---|---|---|
| `state` | Order number on your parcel | Someone else's callback used in your browser (login CSRF) | B2 |
| `code_verifier` | Secret password in your pocket | Thief who stole the `code` from the URL | B4 (Google checks) |
| `code_challenge` | Fingerprint of that password = `SHA256(verifier)` | — (sent up front so Google can check later) | B4 |
| `nonce` | Unique sticker inside the ID token | Replay of an old / stolen ID token | B6 |

### The round trip

```text
⓪ USER CLICKS "Continue with Google"
───────────────────────────────────────────────────────────
GoogleLoginButton.tsx   <a href="/auth/google">        (full page navigation, NOT fetch)
        │  Vite proxy 5173 → FastAPI 8000
        ▼
Ⓐ GET /auth/google — prepare + send user to Google      (routes/auth.py: start_google_login)
───────────────────────────────────────────────────────────
[A1] create state, nonce, code_verifier, code_challenge   (core/security.py)
[A2] MongoDB "google_login_requests":                     (services/google_auth.py)
        { state, nonce, code_verifier, expires_at: +10 min }   ← secrets stay on server
[A3] Set-Cookie: google_oauth_state=<state>; HttpOnly; Path=/auth/google
[A4] 302 → https://accounts.google.com/o/oauth2/v2/auth
          ?client_id=...&redirect_uri=.../auth/google/callback
          &response_type=code&scope=openid email profile
          &state=...&nonce=...&code_challenge=...&code_challenge_method=S256
        │
        ▼
Ⓖ GOOGLE — user picks account / logs in (we never see the Google password)
───────────────────────────────────────────────────────────
Google remembers: client_id, nonce, code_challenge
302 → http://localhost:5173/auth/google/callback?code=4/0A...&state=...
        │  browser also sends cookie: google_oauth_state=<state>
        ▼
Ⓑ GET /auth/google/callback — verify everything          (routes/auth.py: handle_google_callback)
───────────────────────────────────────────────────────────
[B1] read ?code, ?state, ?error from URL               error / missing → /login?error=...
[B2] state in URL == state in cookie ?                 NO → /login?error=...  (CSRF blocked)
[B3] find_one_and_delete google_login_requests(state)  none → expired / already used
        → got nonce + code_verifier  (deleted = one-time use)
[B4] SERVER → GOOGLE  POST https://oauth2.googleapis.com/token
        code + code_verifier + client_id + client_secret
        Google checks: SHA256(code_verifier) == code_challenge ?   (PKCE)
[B5] Google → { id_token (JWT), access_token, expires_in, scope }
[B6] verify_google_id_token():
        signature (Google public keys) · iss · aud == our client_id · exp · nonce · email_verified
        → trusted claims: sub, email, name, picture
[B7] find_or_create_google_user(claims):                 (services/user_service.py)
        sub found        → LOGGED_IN
        email found      → LINKED   ($push google into auth_providers)
        nothing found    → CREATED  (password_hash = None)
        is_active false  → /login?error=...
[B8] create_session(user._id)   ← SAME as normal login (Section 1)
[B9] Set-Cookie: session_id=...; HttpOnly      + delete google_oauth_state cookie
     302 → http://localhost:5173/dashboard
        │
        ▼
Ⓓ DASHBOARD — from here it is exactly Section 1
───────────────────────────────────────────────────────────
AuthContext → GET /auth/me  (Cookie: session_id=...) → get_current_user → 200 → user shown
```

### Where each value travels
| Value | Browser URL | Browser cookie | Our MongoDB | Google |
|---|---|---|---|---|
| `state` | ✅ (to Google and back) | ✅ `google_oauth_state` | ✅ (lookup key) | ✅ echoes it back |
| `nonce` | ✅ (to Google) | ❌ | ✅ | ✅ puts it in ID token |
| `code_challenge` | ✅ (to Google) | ❌ | ❌ | ✅ stores it |
| `code_verifier` | ❌ **never** | ❌ | ✅ | ✅ only in server-to-server call (B4) |
| `client_secret` | ❌ **never** | ❌ | ❌ (`.env`) | ✅ only in B4 |
| `code` | ✅ (from Google) | ❌ | ❌ | ✅ one-time, ~minutes |

### What a failure looks like
| Where | Cause | User sees |
|---|---|---|
| B1 | Clicked Cancel on Google | `/login` → "Google login was cancelled or failed" |
| B2 | Callback link not started in this browser / refresh | `/login` → "Login was not started from this browser" |
| B3 | Took > 10 min or reused | `/login` → "Login request expired" |
| B4 | Wrong verifier / reused code (`invalid_grant`) | `/login` → "Could not complete Google login" |
| B6 | Bad signature / aud / exp / nonce | `/login` → "Google identity could not be verified" |

### One line
**Click → backend creates state/nonce/PKCE → Google login → callback checks state → server exchanges code + verifier for tokens → verifies ID token → finds/links/creates user → creates OUR session cookie → dashboard.**

### See it yourself
1. Log out, click **Continue with Google**, watch the backend terminal: logs `[A1] … [B9]`.
2. DevTools → **Network** → tick **Preserve log** → see `google` (302) → `accounts.google.com` → `callback` (302) → `dashboard` → `me` (200).
3. Compass → `google_login_requests` is empty after login (deleted in B3); `sessions` has a new document.

---

## Video links
youtube link for explain gAuth, oauth
https://www.youtube.com/shorts/DfnwEoTG1Vg
[text](https://www.youtube.com/shorts/PsgoY0hZzYQ)