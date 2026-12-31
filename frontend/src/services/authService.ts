// ---------- Types (match our FastAPI response format) ----------

export type User = {
  id: string;
  name: string;
  email: string;
  created_at: string;
};

export type ApiResponse<T> = {
  success: boolean;
  status_code: number;
  message: string;
  data?: T | null;
  errors?: { field: string; message: string }[] | null;
};

// Phase 4 (JWT) types
export type AccessTokenData = {
  access_token: string;
  token_type: string;
  expires_in: number; // seconds
};

export type JwtMeData = {
  user: User;
  token: { sub: string; type: string; issued_at: number; expires_at: number };
};

// ---------- Step 5.3: CSRF double-submit token ----------

// Read one cookie by name (only works for NON-HttpOnly cookies like "csrf_token")
function readCookie(name: string): string | null {
  const cookie = document.cookie.split("; ").find((row) => row.startsWith(`${name}=`));
  return cookie ? decodeURIComponent(cookie.split("=")[1]) : null;
}

// Get the CSRF token from its cookie; ask the backend for one if it doesn't exist yet
async function getCsrfToken(): Promise<string | null> {
  let csrfToken = readCookie("csrf_token");
  if (!csrfToken) {
    console.log("[SECURITY 5.3] no CSRF cookie yet -> GET /auth/csrf");
    await fetch("/auth/csrf", { credentials: "include" });
    csrfToken = readCookie("csrf_token");
  }
  return csrfToken;
}

// ---------- One helper for every request ----------

// exported so adminService can reuse it (adds the CSRF header on POST)
export async function sendRequest<T>(
  url: string,
  method: string,
  body?: unknown,
  accessToken?: string | null, // Phase 4: added as "Authorization: Bearer <token>"
): Promise<ApiResponse<T>> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (accessToken) {
    headers["Authorization"] = `Bearer ${accessToken}`;
  }

  // Step 5.3: every POST carries the CSRF token in a header (copied from the cookie)
  if (method !== "GET") {
    const csrfToken = await getCsrfToken();
    if (csrfToken) {
      headers["X-CSRF-Token"] = csrfToken;
    }
  }

  const response = await fetch(url, {
    method: method,
    headers: headers,
    credentials: "include", // send + receive cookies
    body: body ? JSON.stringify(body) : undefined,
  });
  return response.json(); // our backend ALWAYS returns { success, status_code, message, ... }
}

// ---------- Auth API functions (session based, Phase 1-3) ----------

export function registerUser(name: string, email: string, password: string) {
  return sendRequest<User>("/auth/register", "POST", { name, email, password });
}

export function loginUser(email: string, password: string) {
  return sendRequest<User>("/auth/login", "POST", { email, password });
}

export function logoutUser() {
  return sendRequest<null>("/auth/logout", "POST");
}

export function getCurrentUser() {
  return sendRequest<User>("/auth/me", "GET");
}

// Step 5.5: end the login on every device
export function logoutFromAllDevices() {
  console.log("[SECURITY 5.5] POST /auth/logout-all");
  return sendRequest<{ sessions_revoked: number; refresh_tokens_revoked: number }>("/auth/logout-all", "POST");
}

// ---------- Phase 4: JWT access token (kept ONLY in JS memory) ----------

// NOT in localStorage / sessionStorage -> an XSS script can't read it from storage,
// and it disappears on page refresh (we get a new one with the refresh cookie).
let accessTokenInMemory: string | null = null;

// If two parts of the app ask for a refresh at the same time, share ONE request
// (each refresh token can be used only once - a second parallel call would look like theft).
let refreshInProgress: Promise<ApiResponse<AccessTokenData>> | null = null;

export function getAccessTokenFromMemory() {
  return accessTokenInMemory;
}

// Step 5.6: refresh the access token BEFORE it expires (at 80% of its life)
let proactiveRefreshTimer: ReturnType<typeof setTimeout> | null = null;

function scheduleProactiveRefresh(expiresInSeconds: number) {
  if (proactiveRefreshTimer) {
    clearTimeout(proactiveRefreshTimer);
  }
  const refreshInSeconds = Math.max(Math.floor(expiresInSeconds * 0.8), 5);
  console.log(`[SECURITY 5.6] access token will be refreshed automatically in ${refreshInSeconds} s (before it expires)`);
  proactiveRefreshTimer = setTimeout(() => {
    refreshAccessToken();
  }, refreshInSeconds * 1000);
}

export function clearAccessToken() {
  accessTokenInMemory = null;
  if (proactiveRefreshTimer) {
    clearTimeout(proactiveRefreshTimer);
    proactiveRefreshTimer = null;
  }
  console.log("[JWT 6] access token removed from memory");
}

// POST /auth/refresh -> the browser sends the HttpOnly refresh cookie automatically
export function refreshAccessToken() {
  if (refreshInProgress) {
    return refreshInProgress;
  }

  console.log("[JWT 5] POST /auth/refresh -> asking for a new access token (refresh cookie sent automatically)");
  refreshInProgress = sendRequest<AccessTokenData>("/auth/refresh", "POST")
    .then((response) => {
      if (response.success && response.data) {
        accessTokenInMemory = response.data.access_token;
        console.log(`[JWT 5] new access token saved in memory (expires in ${response.data.expires_in} s)`);
        scheduleProactiveRefresh(response.data.expires_in); // Step 5.6
      } else {
        accessTokenInMemory = null;
        console.log(`[JWT 5] refresh failed: ${response.status_code} ${response.message}`);
      }
      return response;
    })
    .finally(() => {
      refreshInProgress = null;
    });

  return refreshInProgress;
}

// GET /auth/jwt/me with "Authorization: Bearer <access token>"
// If the access token is missing or expired -> refresh once and retry.
export async function getMeWithAccessToken() {
  if (!accessTokenInMemory) {
    console.log("[JWT 4] no access token in memory -> refreshing first");
    await refreshAccessToken();
  }

  console.log("[JWT 4] GET /auth/jwt/me with header Authorization: Bearer <access token>");
  let response = await sendRequest<JwtMeData>("/auth/jwt/me", "GET", undefined, accessTokenInMemory);

  if (response.status_code === 401) {
    console.log(`[JWT 4] 401 (${response.message}) -> refreshing and retrying once`);
    const refreshResponse = await refreshAccessToken();
    if (refreshResponse.success) {
      response = await sendRequest<JwtMeData>("/auth/jwt/me", "GET", undefined, accessTokenInMemory);
    }
  }

  return response;
}

// POST /auth/jwt/decode -> learning tool: see what is inside a JWT
export function decodeToken(token: string) {
  console.log("[JWT 1] POST /auth/jwt/decode -> decoding header + payload (signature NOT checked)");
  return sendRequest<{ header: object; payload: object; signature_preview: string }>(
    "/auth/jwt/decode",
    "POST",
    { token },
  );
}
