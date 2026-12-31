import { Link } from "react-router-dom";
import GoogleLoginButton from "../components/GoogleLoginButton";
import Login from "../components/Login";

// Page layout around the Login form
function LoginPage() {
  return (
    <div className="auth-card">
      <h1>Login</h1>
      <Login />

      <div className="divider">or</div>
      <GoogleLoginButton />

      <p className="switch-link">
        Don't have an account? <Link to="/register">Register</Link>
      </p>
      <p className="switch-link">
        <Link to="/how-it-works">▶ See how login works (animated)</Link>
      </p>
    </div>
  );
}

export default LoginPage;
