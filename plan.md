# Development Plan – Authentication System (React + FastAPI + MongoDB)

Rules we follow:
- One step at a time. Tick `[x]` only when the step works and is tested.
- Simple code, functions only (no classes in FastAPI except Pydantic schemas).
- Every API returns the same format: `{ "success", "status_code", "message", "data" }`.

---

## Phase 0 – Project Setup
- [x] 0.1 Create `backend/` folder, virtual environment, `requirements.txt`
- [x] 0.2 First FastAPI app (`main.py`) + health route `GET /`
- [x] 0.3 Standard response helper (`core/response.py`) for success/error replies
- [x] 0.4 `.env`, `.env.example`, `.gitignore`, `core/config.py` to read settings
- [x] 0.5 Connect MongoDB (`database/mongodb.py`) + test connection on startup

## Phase 1 – Local Authentication (Register, Hash, Login, Logout)
- [x] 1.1 User request schemas with Pydantic (`models/user.py`): register + login
- [x] 1.2 Password hashing helpers (`core/security.py`): `hash_password`, `verify_password`
- [x] 1.3 `POST /auth/register` – validate, check duplicate email (409), save user (201)
- [x] 1.4 `POST /auth/login` – find user, verify password (401 on wrong), return 200
- [x] 1.5 `POST /auth/logout` – placeholder (finished in Phase 2)
- [x] 1.6 Global error handlers so validation/HTTP errors use our response format
- [x] 1.7 Test all routes in Swagger UI (`/docs`)

## Phase 2 – Session Management (MongoDB sessions + HTTP-only cookies)
- [x] 2.1 Generate random session ID + store its hash in `sessions` collection
- [x] 2.2 Login sets HTTP-only cookie `session_id`
- [x] 2.3 Dependency `get_current_user` – reads cookie, checks session (401 if missing/expired)
- [x] 2.4 `GET /auth/me` – protected route returns logged-in user
- [x] 2.5 Logout revokes session in DB + deletes cookie
- [x] 2.6 Session expiry (`expires_at`) + MongoDB TTL index
- [x] 2.7 Frontend: React + TS (Vite) setup, Vite proxy, `authService.ts`
- [x] 2.8 Frontend: React Router + Register/Login pages
- [x] 2.9 Frontend: `AuthContext.tsx`, `ProtectedRoute.tsx`, Dashboard calls `/auth/me` + logout

## Phase 3 – Google Sign-In (Authorization Code Flow + PKCE + OIDC)
- [x] 3.1 Create Google Cloud OAuth client, add env variables
- [x] 3.2 PKCE helpers: `code_verifier`, `code_challenge`, `state`, `nonce`
- [x] 3.3 `GET /auth/google` – build Google URL, store nonce/verifier in DB + state in cookie, redirect
- [x] 3.4 `GET /auth/google/callback` – validate `state` (403 if mismatch)
- [x] 3.5 Exchange `code` for tokens at Google token endpoint
- [x] 3.6 Verify ID token (signature, iss, aud, exp, nonce) in `services/google_auth.py`
- [x] 3.7 Find or create user by Google `sub` (link to existing email account)
- [x] 3.8 Create our own session + cookie, redirect to frontend
- [x] 3.9 Frontend: "Continue with Google" button
- [x] 3.10 Recap: full Phase 3 cycle (Google login round trip) in `my_understandings.md`

## Phase 4 – JWT (ID tokens, access tokens, refresh tokens, signatures)
- [x] 4.1 Decode a Google ID token manually – see header, payload, signature
- [x] 4.2 `services/token_service.py`: `create_access_token`, `verify_access_token`
- [x] 4.3 `create_refresh_token` (random, HttpOnly cookie) + store refresh token hash in DB
- [x] 4.4 Dependency to protect routes with access token (401 expired / invalid)
- [x] 4.5 `POST /auth/refresh` – rotate refresh token, issue new access token
- [x] 4.6 Compare session auth vs JWT auth (notes in `my_understandings.md` section 3)

## Phase 5 – Production Security
- [x] 5.1 CORS – allow only `FRONTEND_URL` with credentials
- [x] 5.2 Cookie flags – `Secure`, `SameSite`, `HttpOnly`, `max_age`
- [x] 5.3 CSRF protection (double-submit token) for cookie-auth POST routes (403)
- [x] 5.4 Rate limiting on `/auth/login` and `/auth/register` (429)
- [x] 5.5 Session revocation – "logout from all devices"
- [x] 5.6 Token expiration checks + cleanup
- [x] 5.7 Final security checklist review (README section 10)

---

## Progress Log
| Date | Step | Note |
|---|---|---|
| 2026-12-19 | Plan created | Starting Phase 0 |
