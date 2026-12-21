import { Link } from "react-router-dom";
import Register from "../components/Register";

// Page layout around the Register form
function RegisterPage() {
  return (
    <div className="auth-card">
      <h1>Create account</h1>
      <Register />
      <p className="switch-link">
        Already have an account? <Link to="/login">Login</Link>
      </p>
    </div>
  );
}

export default RegisterPage;
