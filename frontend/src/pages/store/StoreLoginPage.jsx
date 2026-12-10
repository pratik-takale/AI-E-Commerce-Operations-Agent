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

  const requestedFrom = location.state?.from;
  const from =
    typeof requestedFrom === "string" &&
    requestedFrom.startsWith("/") &&
    !requestedFrom.startsWith("//") &&
    !requestedFrom.includes("\\")
      ? requestedFrom
      : "/";

  const [mode, setMode] = useState("login");

  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    confirmPassword: "",
  });

  const [errors, setErrors] = useState({});
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  if (user) return <Navigate to={from} replace />;

  const set = (key) => (e) =>
    setForm((f) => ({
      ...f,
      [key]: e.target.value,
    }));

  function validate() {
    const found = {};

    if (mode === "register") {
      if (form.name.trim().length < 2) {
        found.name = "Enter your name (at least 2 characters)";
      } else if (form.name.trim().length > 100) {
        found.name = "Name must not exceed 100 characters";
      }
    }

    if (
      !EMAIL_RE.test(form.email.trim()) ||
      form.email.trim().length > 255
    ) {
      found.email = "Enter a valid email address";
    }

    if (mode === "register") {
      if (
        form.password.length < 8 ||
        form.password.length > 64 ||
        !/\p{L}/u.test(form.password) ||
        !/\p{Nd}/u.test(form.password)
      ) {
        found.password =
          "Use 8–64 characters with at least one letter and one digit";
      } else if (
        new TextEncoder().encode(form.password).length > 72
      ) {
        found.password = "Password is too long";
      }

      if (!form.confirmPassword) {
        found.confirmPassword = "Confirm your password";
      } else if (form.password !== form.confirmPassword) {
        found.confirmPassword = "Passwords do not match";
      }
    } else if (!form.password) {
      found.password = "Enter your password";
    }

    return found;
  }

  async function submit(event) {
    event.preventDefault();

    if (submitting) return;

    const found = validate();

    setErrors(found);
    setError(null);

    if (Object.keys(found).length) return;

    setSubmitting(true);

    try {
      const email = form.email.trim().toLowerCase();

      if (mode === "login") {
        await login(email, form.password);
      } else {
        await register(
          form.name.trim(),
          email,
          form.password
        );
      }

      navigate(from, { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setSubmitting(false);
    }
  }

  function switchMode() {
    setMode(mode === "login" ? "register" : "login");

    setForm((previous) => ({
      ...previous,
      password: "",
      confirmPassword: "",
    }));

    setErrors({});
    setError(null);
    setShowPassword(false);
  }

  return (
    <div className="auth-wrap">
      <form
        className="card login-card"
        onSubmit={submit}
        noValidate
      >
        <h1>
          {mode === "login"
            ? "Welcome to TechNest"
            : "Create your account"}
        </h1>

        <p className="muted small">
          {mode === "login"
            ? "Sign in to shop, track orders and access your AI assistant."
            : "Join TechNest and start your smart shopping journey."}
        </p>

        {notice && (
          <div className="alert alert-info">
            {notice}
          </div>
        )}

        <ErrorMessage error={error} />

        {mode === "register" && (
          <FormField label="Full Name" error={errors.name}>
            <input
              value={form.name}
              onChange={set("name")}
              autoComplete="name"
              placeholder="Enter your full name"
              maxLength={100}
              disabled={submitting}
              autoFocus
            />
          </FormField>
        )}

        <FormField label="Email" error={errors.email}>
          <input
            type="email"
            value={form.email}
            onChange={set("email")}
            autoComplete="username"
            placeholder="Enter your email address"
            maxLength={255}
            disabled={submitting}
            autoFocus={mode === "login"}
          />
        </FormField>

        <FormField label="Password" error={errors.password}>
          <input
            type={showPassword ? "text" : "password"}
            value={form.password}
            onChange={set("password")}
            autoComplete={
              mode === "login"
                ? "current-password"
                : "new-password"
            }
            placeholder="Enter your password"
            maxLength={mode === "register" ? 64 : 128}
            disabled={submitting}
          />
        </FormField>

        {mode === "register" && (
          <FormField
            label="Confirm Password"
            error={errors.confirmPassword}
          >
            <input
              type={showPassword ? "text" : "password"}
              value={form.confirmPassword}
              onChange={set("confirmPassword")}
              autoComplete="new-password"
              placeholder="Confirm your password"
              maxLength={64}
              disabled={submitting}
            />
          </FormField>
        )}

        <label
          className="muted small"
          style={{
            display: "flex",
            alignItems: "center",
            gap: "8px",
            marginBottom: "12px",
          }}
        >
          <input
            type="checkbox"
            checked={showPassword}
            onChange={(e) =>
              setShowPassword(e.target.checked)
            }
          />
          Show password
        </label>

        {mode === "register" && (
          <p className="muted small">
            Password must contain at least 8 characters,
            including one letter and one number.
          </p>
        )}

        <button
          type="submit"
          className="btn btn-primary btn-block"
          disabled={submitting}
        >
          {submitting
            ? "Please wait..."
            : mode === "login"
            ? "Sign in"
            : "Create account"}
        </button>

        <p className="muted small">
          {mode === "login"
            ? "New to TechNest? "
            : "Already have an account? "}

          <button
            type="button"
            className="link-btn"
            onClick={switchMode}
            disabled={submitting}
          >
            {mode === "login"
              ? "Create an account"
              : "Sign in"}
          </button>
        </p>
      </form>
    </div>
  );
}