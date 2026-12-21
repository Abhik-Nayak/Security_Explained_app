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
