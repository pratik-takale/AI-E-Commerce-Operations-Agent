import { Link, Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import Spinner from "./Spinner";

export default function ProtectedRoute({ children, role = null, loginPath = "/login" }) {
  const { user, booting, logout } = useAuth();
  const location = useLocation();

  if (booting) return <Spinner fullPage label="Checking your session..." />;
  if (!user) {
    return <Navigate to={loginPath} replace state={{ from: location.pathname + location.search }} />;
  }
  // The server enforces roles on every request; this screen is only a friendly message
  if (role && user.role !== role) {
    return (
      <div className="login-page">
        <div className="card login-card">
          <h2>Access denied</h2>
          <p className="muted">This area is for {role} accounts only.</p>
          <Link className="btn btn-primary" to="/">Back to the store</Link>{" "}
          <button type="button" className="btn" onClick={logout}>Sign out</button>
        </div>
      </div>
    );
  }
  return children;
}