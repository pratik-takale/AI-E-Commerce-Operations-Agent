import { Link } from "react-router-dom";

export default function NotFoundPage() {
  return (
    <div className="login-page">
      <div className="card login-card">
        <h1>Page not found</h1>
        <p className="muted">The page you are looking for does not exist.</p>
        <Link className="btn btn-primary" to="/">Go to dashboard</Link>
      </div>
    </div>
  );
}