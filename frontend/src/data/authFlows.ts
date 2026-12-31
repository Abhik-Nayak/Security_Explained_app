// Step-by-step data for the animated "How it works" page.
// Each step = one message (packet) moving from one actor to another, or one action inside an actor (from === to).

export type ActorId = "browser" | "backend" | "mongodb" | "google";

export type Screen = "login" | "typing" | "clicked" | "loading" | "dashboard" | "google" | "logged-out";

export type FlowStep = {
  from: ActorId;
  to: ActorId;
  label: string;          // short text on the moving packet
  title: string;          // step headline
  details: string[];      // 2-3 short bullets
  code?: string;          // where this happens in OUR code
  screen?: Screen;        // what the mock browser shows from this step on
  table?: string;         // MongoDB table touched in this step
  cookies?: string[];     // browser cookie jar from this step on
  memory?: string | null; // access token in React memory from this step on
};

export type AuthFlow = {
  id: string;
  name: string;
  emoji: string;
  summary: string;
  actors: ActorId[];
  startScreen: Screen;
  startCookies: string[];
  startMemory: string | null;
  steps: FlowStep[];
};

// Cookie labels (values are fake previews)
const SESSION_COOKIE = "my_cookie = a9f3c1… (HttpOnly)";
const REFRESH_COOKIE = "refresh_token = 7c1e9b… (HttpOnly, /auth)";
const NEW_REFRESH_COOKIE = "refresh_token = d42f07… (HttpOnly, /auth) NEW";
const CSRF_COOKIE = "csrf_token = k2p9xq… (JS can read)";
const STATE_COOKIE = "google_oauth_state = s8Ld2w… (10 min)";
const ACCESS_TOKEN = "eyJhbGciOiJIUzI1NiJ9… (expires in 15 min)";

const LOGGED_IN_COOKIES = [SESSION_COOKIE, REFRESH_COOKIE, CSRF_COOKIE];

export const AUTH_FLOWS: AuthFlow[] = [
  // ------------------------------------------------------------------
  {
    id: "login",
    name: "Email login → session",
    emoji: "🔐",
    summary: "From typing your password to getting a session cookie.",
    actors: ["browser", "backend", "mongodb"],
    startScreen: "login",
    startCookies: [],
    startMemory: null,
    steps: [
      {
        from: "browser", to: "browser", label: "type email + password", screen: "typing",
        title: "User fills in the Login page",
        details: ["React keeps the values in state (useState).", "Nothing is sent to the server yet."],
        code: "components/Login.tsx",
      },
      {
        from: "browser", to: "backend", label: "POST /auth/login", screen: "clicked",
        title: "Click Login → request goes to the backend",
        details: ["Body: { email, password } as JSON.", "fetch(..., credentials: \"include\") so cookies can come back.", "Vite proxy forwards /auth → FastAPI on :8000."],
        code: "services/authService.ts → loginUser()",
      },
      {
        from: "backend", to: "backend", label: "validate + rate limit", screen: "loading",
        title: "Backend checks the request first",
        details: ["Pydantic validates the email format (bad input → 422).", "Rate limit: max 5 logins per minute per IP (else 429)."],
        code: "routes/auth.py → login()",
      },
      {
        from: "backend", to: "mongodb", label: "find user by email", table: "users",
        title: "Look up the user",
        details: ["users.find_one({ email })", "email has a UNIQUE index → fast and no duplicates."],
        code: "services/user_service.py → find_user_by_email()",
      },
      {
        from: "mongodb", to: "backend", label: "user + password_hash", table: "users",
        title: "MongoDB returns the user row",
        details: ["Only the bcrypt HASH is stored, never the real password."],
      },
      {
        from: "backend", to: "backend", label: "bcrypt.verify ✔",
        title: "Check the password",
        details: ["bcrypt hashes the typed password and compares.", "Wrong email OR password → same 401 message (attackers learn nothing)."],
        code: "core/security.py → verify_password()",
      },
      {
        from: "backend", to: "mongodb", label: "insert session (hash only)", table: "sessions",
        title: "Create a session",
        details: ["Random session_id = secrets.token_urlsafe(32).", "DB stores only HMAC(session_id) + user_id + expires_at.", "A DB leak does not leak usable session IDs."],
        code: "services/session_service.py → create_session()",
      },
      {
        from: "backend", to: "mongodb", label: "insert refresh token (hash)", table: "refresh_tokens",
        title: "Create a refresh token (for JWT)",
        details: ["Another random value, stored as a hash, valid 7 days.", "Used later to get short-lived access tokens."],
        code: "services/token_service.py → create_refresh_token()",
      },
      {
        from: "backend", to: "browser", label: "200 OK + Set-Cookie", cookies: LOGGED_IN_COOKIES,
        title: "Session ID is sent back to the browser",
        details: ["Set-Cookie: my_cookie (HttpOnly → JavaScript can't read it).", "Also refresh_token (HttpOnly) and csrf_token (readable, for CSRF).", "Body: public user data only, no password hash."],
        code: "core/cookies.py → set_session_cookie()",
      },
      {
        from: "browser", to: "browser", label: "go to /dashboard", screen: "dashboard",
        title: "Logged in!",
        details: ["AuthContext saves the user and opens the Dashboard.", "From now on the browser sends my_cookie automatically on every /auth request."],
        code: "context/AuthContext.tsx → saveLoggedInUser()",
      },
    ],
  },

  // ------------------------------------------------------------------
  {
    id: "me",
    name: "Every page load → who am I?",
    emoji: "🍪",
    summary: "How the session cookie proves who you are on each request.",
    actors: ["browser", "backend", "mongodb"],
    startScreen: "loading",
    startCookies: LOGGED_IN_COOKIES,
    startMemory: null,
    steps: [
      {
        from: "browser", to: "backend", label: "GET /auth/me + cookie",
        title: "Page reload → ask the backend who is logged in",
        details: ["The browser attaches my_cookie automatically.", "React never reads or touches the cookie."],
        code: "context/AuthContext.tsx → getCurrentUser()",
      },
      {
        from: "backend", to: "backend", label: "HMAC(cookie value)",
        title: "Hash the cookie value",
        details: ["Same HMAC-SHA256 + SESSION_SECRET as at login.", "We search by hash because the DB only has hashes."],
        code: "core/dependencies.py → get_current_user()",
      },
      {
        from: "backend", to: "mongodb", label: "find session by hash", table: "sessions",
        title: "Find an active session",
        details: ["Must match: session_id_hash, revoked = false, expires_at > now."],
        code: "services/session_service.py → find_active_session()",
      },
      {
        from: "mongodb", to: "backend", label: "session { user_id }", table: "sessions",
        title: "Session found",
        details: ["The session row points to the user with user_id."],
      },
      {
        from: "backend", to: "mongodb", label: "find user by _id", table: "users",
        title: "Load the user",
        details: ["users.find_one({ _id: user_id })"],
        code: "services/user_service.py → find_user_by_id()",
      },
      {
        from: "mongodb", to: "backend", label: "user row", table: "users",
        title: "User found",
        details: ["Backend removes password_hash before answering."],
      },
      {
        from: "backend", to: "browser", label: "200 { user }", screen: "dashboard",
        title: "Dashboard shows the user",
        details: ["No / expired / revoked session → 401 → ProtectedRoute sends you to /login."],
        code: "components/ProtectedRoute.tsx",
      },
    ],
  },

  // ------------------------------------------------------------------
  {
    id: "jwt",
    name: "JWT access + refresh token",
    emoji: "🎟️",
    summary: "Short-lived access token in memory, refreshed with an HttpOnly cookie.",
    actors: ["browser", "backend", "mongodb"],
    startScreen: "dashboard",
    startCookies: LOGGED_IN_COOKIES,
    startMemory: null,
    steps: [
      {
        from: "browser", to: "backend", label: "POST /auth/refresh",
        title: "Ask for an access token",
        details: ["Browser sends the refresh_token cookie (path /auth).", "React adds header X-CSRF-Token (copied from csrf_token cookie)."],
        code: "services/authService.ts → refreshAccessToken()",
      },
      {
        from: "backend", to: "backend", label: "CSRF check ✔",
        title: "CSRF double-submit check",
        details: ["csrf_token cookie must equal the X-CSRF-Token header.", "Another website can't read our cookie → can't copy it → 403."],
        code: "core/dependencies.py → verify_csrf_token()",
      },
      {
        from: "backend", to: "mongodb", label: "rotate refresh token", table: "refresh_tokens",
        title: "Rotate: old token dies, new one is created",
        details: ["Old row → revoked 'rotated', new row inserted.", "If an old token is used again → theft → ALL tokens of the user revoked."],
        code: "services/token_service.py → rotate_refresh_token()",
      },
      {
        from: "backend", to: "backend", label: "sign JWT (HS256)",
        title: "Create the access token",
        details: ["Payload: sub (user id), email, type: access, exp = now + 15 min.", "Signed with JWT_SECRET → nobody can change it without breaking the signature."],
        code: "services/token_service.py → create_access_token()",
      },
      {
        from: "backend", to: "browser", label: "access_token + new cookie", memory: ACCESS_TOKEN,
        cookies: [SESSION_COOKIE, NEW_REFRESH_COOKIE, CSRF_COOKIE],
        title: "Access token stored in React memory",
        details: ["Kept in a JS variable, NOT localStorage (safer against XSS).", "New refresh_token cookie replaces the old one."],
      },
      {
        from: "browser", to: "backend", label: "GET /auth/jwt/me + Bearer",
        title: "Call an API with the JWT",
        details: ["Header: Authorization: Bearer eyJ…", "Works without any cookie (good for mobile apps / other APIs)."],
        code: "services/authService.ts → getMeWithAccessToken()",
      },
      {
        from: "backend", to: "backend", label: "verify signature + exp",
        title: "Verify the JWT",
        details: ["Signature valid? Not expired? type = access?", "No session lookup needed — the token itself proves the user."],
        code: "core/dependencies.py → get_current_user_from_access_token()",
      },
      {
        from: "backend", to: "mongodb", label: "check user + tokens_revoked_at", table: "users",
        title: "Make sure the user still exists",
        details: ["If 'logout from all devices' happened after the token was issued → 401."],
      },
      {
        from: "backend", to: "browser", label: "200 { user, claims }",
        title: "Response returned",
        details: ["Expired token → 401 → React refreshes once and retries."],
      },
      {
        from: "browser", to: "browser", label: "auto refresh at 12 min",
        title: "Refresh before it expires",
        details: ["A timer refreshes at 80% of 15 min → the user never sees a 401."],
        code: "services/authService.ts → scheduleProactiveRefresh()",
      },
    ],
  },

  // ------------------------------------------------------------------
  {
    id: "google",
    name: "Google login (OIDC + PKCE)",
    emoji: "🟦",
    summary: "Authorization Code Flow with PKCE, state and nonce.",
    actors: ["browser", "backend", "google", "mongodb"],
    startScreen: "login",
    startCookies: [],
    startMemory: null,
    steps: [
      {
        from: "browser", to: "backend", label: "GET /auth/google", screen: "clicked",
        title: "Click 'Continue with Google'",
        details: ["It's a normal link → full page navigation, not fetch."],
        code: "components/GoogleLoginButton.tsx",
      },
      {
        from: "backend", to: "mongodb", label: "save state, nonce, verifier", table: "google_login_requests", screen: "loading",
        title: "Prepare a one-time login request",
        details: ["state (anti-CSRF), nonce (anti-replay), code_verifier (PKCE secret).", "Auto-deleted after 10 minutes (TTL)."],
        code: "services/google_auth.py → save_google_login_request()",
      },
      {
        from: "backend", to: "browser", label: "302 → Google + state cookie", cookies: [STATE_COOKIE],
        title: "Redirect to Google",
        details: ["URL has client_id, redirect_uri, state, nonce, code_challenge = SHA256(verifier).", "The code_verifier itself never leaves the backend."],
        code: "services/google_auth.py → build_google_login_url()",
      },
      {
        from: "browser", to: "google", label: "user signs in at Google", screen: "google",
        title: "User logs in on Google's page",
        details: ["Our app never sees the Google password."],
      },
      {
        from: "google", to: "browser", label: "302 → callback ?code&state",
        title: "Google sends the user back",
        details: ["With a one-time authorization code + the same state."],
      },
      {
        from: "browser", to: "backend", label: "callback + state cookie", screen: "loading",
        title: "Callback reaches the backend",
        details: ["state in URL must equal the google_oauth_state cookie → else rejected."],
        code: "routes/auth.py → google_callback()",
      },
      {
        from: "backend", to: "mongodb", label: "take request by state", table: "google_login_requests",
        title: "Load + delete the saved request",
        details: ["find_one_and_delete → each state works only once."],
      },
      {
        from: "backend", to: "google", label: "code + code_verifier + secret",
        title: "Exchange the code (server to server)",
        details: ["PKCE: Google checks SHA256(code_verifier) == code_challenge.", "client_secret stays on the backend only."],
        code: "services/google_auth.py → exchange_code_for_tokens()",
      },
      {
        from: "google", to: "backend", label: "id_token (signed JWT)",
        title: "Google returns an ID token",
        details: ["A JWT signed by Google (RS256) with sub, email, nonce."],
      },
      {
        from: "backend", to: "backend", label: "verify id_token ✔",
        title: "Verify the ID token",
        details: ["Signature (Google public keys), iss, aud, exp, nonce, email_verified."],
        code: "services/google_auth.py → verify_google_id_token()",
      },
      {
        from: "backend", to: "mongodb", label: "find / link / create user", table: "users",
        title: "Find the user by Google 'sub'",
        details: ["Returning user → login. Same email → link Google. New → create."],
        code: "services/user_service.py → find_or_create_google_user()",
      },
      {
        from: "backend", to: "mongodb", label: "insert session + refresh token", table: "sessions",
        title: "Same session as email login",
        details: ["From here on Google users and email users work the same way."],
      },
      {
        from: "backend", to: "browser", label: "302 /dashboard + Set-Cookie", cookies: LOGGED_IN_COOKIES, screen: "dashboard",
        title: "Logged in with Google!",
        details: ["State cookie cleared, session + refresh + CSRF cookies set."],
      },
    ],
  },

  // ------------------------------------------------------------------
  {
    id: "logout",
    name: "Logout / logout all devices",
    emoji: "🚪",
    summary: "Revoking sessions and tokens on the server.",
    actors: ["browser", "backend", "mongodb"],
    startScreen: "dashboard",
    startCookies: LOGGED_IN_COOKIES,
    startMemory: ACCESS_TOKEN,
    steps: [
      {
        from: "browser", to: "backend", label: "POST /auth/logout-all",
        title: "Click 'Logout from all devices'",
        details: ["Sends cookies + X-CSRF-Token header (POST → CSRF check).", "Normal 'Logout' does the same for THIS browser only."],
        code: "services/authService.ts → logoutFromAllDevices()",
      },
      {
        from: "backend", to: "mongodb", label: "revoke ALL sessions", table: "sessions",
        title: "Every session of the user → revoked",
        details: ["update_many({ user_id }, revoked = true) → phone, laptop, everything."],
        code: "services/session_service.py → revoke_all_sessions_for_user()",
      },
      {
        from: "backend", to: "mongodb", label: "revoke ALL refresh tokens", table: "refresh_tokens",
        title: "No device can get a new access token",
        details: ["All refresh_tokens rows of the user → revoked."],
        code: "services/token_service.py → revoke_all_refresh_tokens_for_user()",
      },
      {
        from: "backend", to: "mongodb", label: "users.tokens_revoked_at = now", table: "users",
        title: "Kill old JWTs too",
        details: ["A JWT can't be deleted → any token issued before this time is rejected."],
        code: "services/user_service.py → mark_all_tokens_revoked()",
      },
      {
        from: "backend", to: "browser", label: "200 + clear cookies", cookies: [], memory: null, screen: "logged-out",
        title: "This browser is logged out",
        details: ["Cookies cleared, React forgets the access token."],
      },
      {
        from: "browser", to: "backend", label: "other device: GET /auth/me",
        title: "Meanwhile on your phone…",
        details: ["Its cookie still exists, but the session row is revoked."],
      },
      {
        from: "backend", to: "browser", label: "401 Unauthorized",
        title: "Every device is logged out",
        details: ["Session revoked, refresh token revoked, old JWT rejected → back to /login."],
      },
    ],
  },
];
