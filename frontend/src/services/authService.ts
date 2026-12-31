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

// ---------- One helper for every request ----------

async function sendRequest<T>(
  url: string,
  method: string,
  body?: unknown,
  accessToken?: string | null, // Phase 4: added as "Authorization: Bearer <token>"
): Promise<ApiResponse<T>> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (accessToken) {
    headers["Authorization"] = `Bearer ${accessToken}`;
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

export function clearAccessToken() {
  accessTokenInMemory = null;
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
