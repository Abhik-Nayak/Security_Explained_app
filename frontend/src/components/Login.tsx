import { useState } from "react";
import type { FormEvent } from "react";
import { useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { loginUser } from "../services/authService";

// Login form: collects email/password and calls POST /auth/login
function Login() {
  const navigate = useNavigate();
  const location = useLocation();
  const { saveLoggedInUser } = useAuth();

  const [searchParams] = useSearchParams();

  // Message sent from the Register page after a successful sign-up
  const successMessage = (location.state as { message?: string } | null)?.message ?? "";

  // Error sent by the backend after a failed Google login: /login?error=...
  const googleErrorMessage = searchParams.get("error") ?? "";

  // Form fields
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  // UI state
  const [errorMessage, setErrorMessage] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  async function handleLoginSubmit(event: FormEvent) {
    event.preventDefault(); // stop the browser from reloading the page
    setErrorMessage("");
    setIsLoading(true);

    const response = await loginUser(email, password);
    setIsLoading(false);

    if (response.success && response.data) {
      // 200 -> backend has set the session cookie; remember the user, go to dashboard
      saveLoggedInUser(response.data);
      navigate("/dashboard");
      return;
    }

    // 401 / 403 / 422 -> show backend message
    setErrorMessage(response.message);
  }

  return (
    <form className="auth-form" onSubmit={handleLoginSubmit}>
      {successMessage && <p className="message success">{successMessage}</p>}
      {googleErrorMessage && <p className="message error">{googleErrorMessage}</p>}

      <label>
        Email
        <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
      </label>

      <label>
        Password
        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
      </label>

      {errorMessage && <p className="message error">{errorMessage}</p>}

      <button type="submit" disabled={isLoading}>
        {isLoading ? "Logging in..." : "Login"}
      </button>
    </form>
  );
}

export default Login;
