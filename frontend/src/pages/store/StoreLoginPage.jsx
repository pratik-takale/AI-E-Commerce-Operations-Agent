import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import ErrorMessage from "../../components/ErrorMessage";
import FormField from "../../components/FormField";
import { useAuth } from "../../context/AuthContext";

const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export default function StoreLoginPage() {
  const { user, login, register, notice } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = location.state?.from || "/";

  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [errors, setErrors] = useState({});
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  if (user) return <Navigate to={from} replace />;

  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));

  function validate() {
    const found = {};
    if (mode === "register" && form.name.trim().length < 2) found.name = "Enter your name (at least 2 characters)";
    if (!EMAIL_RE.test(form.email.trim())) found.email = "Enter a valid email address";
    if (mode === "register") {
      if (form.password.length < 8 || !/[A-Za-z]/.test(form.password) || !/\d/.test(form.password)) {
        found.password = "At least 8 characters with a letter and a digit";
      }
    } else if (!form.password) {
      found.password = "Enter your password";
    }
    return found;
  }

  async function submit(event) {
    event.preventDefault();
    const found = validate();
    setErrors(found);
    setError(null);
    if (Object.keys(found).length) return;
    setSubmitting(true);
    try {
      if (mode === "login") await login(form.email.trim(), form.password);
      else await register(form.name.trim(), form.email.trim(), form.password);
      navigate(from, { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="auth-wrap">
      <form className="card login-card" onSubmit={submit} noValidate>
        <h1>{mode === "login" ? "Sign in" : "Create your account"}</h1>
        {notice && <div className="alert alert-info">{notice}</div>}
        <ErrorMessage error={error} />
        {mode === "register" && (
          <FormField label="Name" error={errors.name}>
            <input value={form.name} onChange={set("name")} autoComplete="name" autoFocus />
          </FormField>
        )}
        <FormField label="Email" error={errors.email}>
          <input type="email" value={form.email} onChange={set("email")} autoComplete="username" autoFocus={mode === "login"} />
        </FormField>
        <FormField label="Password" error={errors.password}>
          <input type="password" value={form.password} onChange={set("password")} autoComplete={mode === "login" ? "current-password" : "new-password"} />
        </FormField>
        <button type="submit" className="btn btn-primary btn-block" disabled={submitting}>
          {submitting ? "Please wait..." : mode === "login" ? "Sign in" : "Create account"}
        </button>
        <p className="muted small">
          {mode === "login" ? "New here? " : "Already have an account? "}
          <button type="button" className="link-btn" onClick={() => { setMode(mode === "login" ? "register" : "login"); setErrors({}); setError(null); }}>
            {mode === "login" ? "Create an account" : "Sign in"}
          </button>
        </p>
        {/* <p className="muted small">Demo customer: rahul@demo.example.com / Demo@1234 (local demo data only)</p> */}
      </form>
    </div>
  );
}