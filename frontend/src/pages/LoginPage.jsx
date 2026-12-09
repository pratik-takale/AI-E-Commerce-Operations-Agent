import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import ErrorMessage from "../components/ErrorMessage";
import FormField from "../components/FormField";
import { useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const { user, login, notice } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  if (user?.role === "admin") return <Navigate to={location.state?.from || "/admin"} replace />;

  async function handleSubmit(event) {
    event.preventDefault();
    setError(null);
    if (!email.trim() || !password) {
      setError(new Error("Enter your email and password."));
      return;
    }
    setSubmitting(true);
    try {
      await login(email.trim(), password, "admin");
      navigate(location.state?.from || "/admin", { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="login-page">
      <form className="card login-card" onSubmit={handleSubmit} noValidate>
        <h1>AI Commerce Admin</h1>
        <p className="muted">Sign in with an admin account.</p>
        {notice && <div className="alert alert-info">{notice}</div>}
        <ErrorMessage error={error} />
        <FormField label="Email">
          <input type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} autoFocus />
        </FormField>
        <FormField label="Password">
          <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </FormField>
        <button type="submit" className="btn btn-primary btn-block" disabled={submitting}>
          {submitting ? "Signing in..." : "Sign in"}
        </button>
        {/* <p className="muted small">Demo admin: admin@demo.example.com / Demo@1234 (local demo data only)</p> */}
      </form>
    </div>
  );
}