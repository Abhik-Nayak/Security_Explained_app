import { Link } from "react-router-dom";
import GoogleLoginButton from "../components/GoogleLoginButton";
import Register from "../components/Register";

// Page layout around the Register form
function RegisterPage() {
  return (
    <div className="auth-card">
      <h1>Create account</h1>
      <Register />

      <div className="divider">or</div>
      <GoogleLoginButton />

      <p className="switch-link">
        Already have an account? <Link to="/login">Login</Link>
      </p>
    </div>
  );
}

export default RegisterPage;
