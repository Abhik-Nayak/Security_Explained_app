import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

// Shows the page only for logged-in users, otherwise sends them to /login
function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, isCheckingSession } = useAuth();

  // 1. Still waiting for /auth/me -> don't decide yet
  if (isCheckingSession) {
    return <p className="center-text">Checking your session...</p>;
  }

  // 2. Not logged in (401) -> go to login
  if (!user) {
    return <Navigate to="/login" replace />;
  }

  // 3. Logged in -> show the page
  return <>{children}</>;
}

export default ProtectedRoute;
