import { createContext, useContext, useEffect, useState } from "react";
import type { ReactNode } from "react";
import {
  clearAccessToken,
  getCurrentUser,
  logoutFromAllDevices,
  logoutUser,
  refreshAccessToken,
} from "../services/authService";
import type { User } from "../services/authService";

// What every component can read from the auth context
type AuthContextValue = {
  user: User | null;                      // logged-in user, or null
  isCheckingSession: boolean;             // true while asking /auth/me on page load
  saveLoggedInUser: (user: User) => void; // call after a successful login
  logout: () => Promise<void>;            // call to log out
  logoutAll: () => Promise<string>;       // Step 5.5: log out on every device, returns the message
};

const AuthContext = createContext<AuthContextValue | null>(null);

// Wraps the whole app and keeps the logged-in user in one place
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isCheckingSession, setIsCheckingSession] = useState(true);

  // On page load / refresh: ask the backend "who am I?" (cookie is sent automatically)
  useEffect(() => {
    async function checkCurrentSession() {
      const response = await getCurrentUser();
      setUser(response.success && response.data ? response.data : null); // 200 -> user, 401 -> null
      setIsCheckingSession(false);

      // Phase 4: logged in -> get a JWT access token (it was lost on page refresh, it lives in memory)
      if (response.success) {
        await refreshAccessToken();
      }
    }
    checkCurrentSession();
  }, []);

  function saveLoggedInUser(loggedInUser: User) {
    setUser(loggedInUser);
    refreshAccessToken(); // Phase 4: login set the refresh cookie -> get the first access token
  }

  async function logout() {
    await logoutUser(); // backend revokes session + refresh token, deletes both cookies
    clearAccessToken(); // Phase 4: forget the access token in memory
    setUser(null);
  }

  async function logoutAll() {
    const response = await logoutFromAllDevices(); // backend revokes ALL sessions + refresh tokens
    clearAccessToken();
    setUser(null);
    return response.success && response.data
      ? `${response.message} (${response.data.sessions_revoked} sessions, ${response.data.refresh_tokens_revoked} refresh tokens revoked)`
      : response.message;
  }

  return (
    <AuthContext.Provider value={{ user, isCheckingSession, saveLoggedInUser, logout, logoutAll }}>
      {children}
    </AuthContext.Provider>
  );
}

// Shortcut hook: const { user, logout } = useAuth();
export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside <AuthProvider>");
  }
  return context;
}
