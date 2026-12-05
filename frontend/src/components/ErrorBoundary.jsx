import { Component } from "react";

export default class ErrorBoundary extends Component {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error) {
    console.error("UI crashed:", error);
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="login-page">
        <div className="card login-card">
          <h2>Something went wrong</h2>
          <p className="muted">The page crashed. Reload to continue.</p>
          <button type="button" className="btn btn-primary" onClick={() => window.location.reload()}>
            Reload
          </button>
        </div>
      </div>
    );
  }
}