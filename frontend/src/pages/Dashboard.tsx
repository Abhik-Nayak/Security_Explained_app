import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import {
  decodeToken,
  getAccessTokenFromMemory,
  getMeWithAccessToken,
  refreshAccessToken,
} from "../services/authService";

// Protected page: shows the logged-in user (from /auth/me), a JWT test panel and a logout button
function Dashboard() {
  const { user, logout, logoutAll } = useAuth();
  const navigate = useNavigate();
  const [jwtResult, setJwtResult] = useState("Click a button to test the JWT flow");

  async function handleLogoutClick() {
    await logout();
    navigate("/login");
  }

  // Step 5.5: end the login on every device (phone, laptop, other browsers)
  async function handleLogoutAllClick() {
    const message = await logoutAll();
    navigate("/login", { state: { message } });
  }

  // ---------- Phase 4: JWT test panel ----------

  async function handleCallJwtApiClick() {
    const response = await getMeWithAccessToken();
    setJwtResult(JSON.stringify(response, null, 2));
  }

  async function handleRefreshClick() {
    const response = await refreshAccessToken();
    // never show the full token on screen -> preview only (copy, so the real token in memory is untouched)
    const safeResponse = response.success && response.data
      ? { ...response, data: { ...response.data, access_token: response.data.access_token.slice(0, 25) + "..." } }
      : response;
    setJwtResult(JSON.stringify(safeResponse, null, 2));
  }

  async function handleDecodeClick() {
    const accessToken = getAccessTokenFromMemory();
    if (!accessToken) {
      setJwtResult("No access token in memory yet - click 'Refresh access token' first");
      return;
    }
    const response = await decodeToken(accessToken);
    setJwtResult(JSON.stringify(response, null, 2));
  }

  // ProtectedRoute guarantees user exists here; this is just for TypeScript
  if (!user) return null;

  return (
    <div className="auth-card dashboard-card">
      <h1>Welcome, {user.name} 👋</h1>

      <table className="user-table">
        <tbody>
          <tr><th>User ID</th><td>{user.id}</td></tr>
          <tr><th>Email</th><td>{user.email}</td></tr>
          <tr><th>Joined</th><td>{new Date(user.created_at).toLocaleString()}</td></tr>
        </tbody>
      </table>

      <div className="dashboard-links">
        <button className="db-open-button" onClick={() => navigate("/database")}>
          🗄️ Open database viewer
        </button>
        <button className="hiw-open-button" onClick={() => navigate("/how-it-works")}>
          ▶ How it works
        </button>
      </div>

      <h2 className="panel-title">JWT test panel (Phase 4)</h2>
      <div className="jwt-buttons">
        <button onClick={handleCallJwtApiClick}>Call JWT API</button>
        <button onClick={handleRefreshClick}>Refresh access token</button>
        <button onClick={handleDecodeClick}>Decode my access token</button>
      </div>
      <pre className="jwt-result">{jwtResult}</pre>

      <div className="logout-buttons">
        <button className="logout-button" onClick={handleLogoutClick}>
          Logout
        </button>
        <button className="logout-all-button" onClick={handleLogoutAllClick}>
          Logout from all devices
        </button>
      </div>
    </div>
  );
}

export default Dashboard;
