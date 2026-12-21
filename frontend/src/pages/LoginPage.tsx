import { Link } from "react-router-dom";
import Login from "../components/Login";

// Page layout around the Login form
function LoginPage() {
  return (
    <div className="auth-card">
      <h1>Login</h1>
      <Login />
      <p className="switch-link">
        Don't have an account? <Link to="/register">Register</Link>
      </p>
    </div>
  );
}

export default LoginPage;
