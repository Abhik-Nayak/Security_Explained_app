import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

// Protected page: shows the logged-in user (from /auth/me) and a logout button
function Dashboard() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  async function handleLogoutClick() {
    await logout();
    navigate("/login");
  }

  // ProtectedRoute guarantees user exists here; this is just for TypeScript
  if (!user) return null;

  return (
    <div className="auth-card">
      <h1>Welcome, {user.name} 👋</h1>

      <table className="user-table">
        <tbody>
          <tr><th>User ID</th><td>{user.id}</td></tr>
          <tr><th>Email</th><td>{user.email}</td></tr>
          <tr><th>Joined</th><td>{new Date(user.created_at).toLocaleString()}</td></tr>
        </tbody>
      </table>

      <button className="logout-button" onClick={handleLogoutClick}>
        Logout
      </button>
    </div>
  );
}

export default Dashboard;
