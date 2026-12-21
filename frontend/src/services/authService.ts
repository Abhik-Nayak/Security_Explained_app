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

// ---------- One helper for every request ----------

async function sendRequest<T>(url: string, method: string, body?: unknown): Promise<ApiResponse<T>> {
  const response = await fetch(url, {
    method: method,
    headers: { "Content-Type": "application/json" },
    credentials: "include", // send + receive cookies
    body: body ? JSON.stringify(body) : undefined,
  });
  return response.json(); // our backend ALWAYS returns { success, status_code, message, ... }
}

// ---------- Auth API functions ----------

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
