import { useState } from "react";
import type { FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { registerUser } from "../services/authService";

// Register form: collects name/email/password and calls POST /auth/register
function Register() {
  const navigate = useNavigate();

  // Form fields
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  // UI state
  const [errorMessage, setErrorMessage] = useState("");
  const [fieldErrors, setFieldErrors] = useState<{ field: string; message: string }[]>([]);
  const [isLoading, setIsLoading] = useState(false);

  async function handleRegisterSubmit(event: FormEvent) {
    event.preventDefault(); // stop the browser from reloading the page
    setErrorMessage("");
    setFieldErrors([]);
    setIsLoading(true);

    const response = await registerUser(name, email, password);
    setIsLoading(false);

    if (response.success) {
      // 201 -> go to login page and show the success message there
      navigate("/login", { state: { message: response.message } });
      return;
    }

    // 409 / 422 / 500 -> show backend message (+ field errors for 422)
    setErrorMessage(response.message);
    setFieldErrors(response.errors ?? []);
  }

  return (
    <form className="auth-form" onSubmit={handleRegisterSubmit}>
      <label>
        Name
        <input type="text" value={name} onChange={(e) => setName(e.target.value)} required />
      </label>

      <label>
        Email
        <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
      </label>

      <label>
        Password
        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
      </label>

      {errorMessage && <p className="message error">{errorMessage}</p>}
      {fieldErrors.map((error) => (
        <p key={error.field} className="field-error">
          {error.field}: {error.message}
        </p>
      ))}

      <button type="submit" disabled={isLoading}>
        {isLoading ? "Creating account..." : "Register"}
      </button>
    </form>
  );
}

export default Register;
