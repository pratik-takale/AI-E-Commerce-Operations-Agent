import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { ApiError, setUnauthorizedHandler, tokenStorage } from "../services/api";
import { authService } from "../services/authService";

const AuthContext = createContext(null);

// Read the expiry time (seconds) from the JWT payload. Only used to log out on time;
// the server always verifies the token itself.
function getTokenExpiry(token) {
  try {
    const payload = JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
    return typeof payload.exp === "number" ? payload.exp : null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [booting, setBooting] = useState(Boolean(tokenStorage.get()));
  const [notice, setNotice] = useState(null);

  const logout = useCallback(() => {
    tokenStorage.clear();
    setUser(null);
  }, []);

  // A 401 from any request ends the session
  useEffect(() => {
    setUnauthorizedHandler(() => {
      setUser(null);
      setNotice("Your session expired. Please sign in again.");
    });
  }, []);

  // Restore the session after a page refresh
  useEffect(() => {
    if (!tokenStorage.get()) return undefined;
    const controller = new AbortController();
    authService
      .me(controller.signal)
      .then((me) => {
        if (me.role === "admin") setUser(me);
        else tokenStorage.clear();
      })
      .catch(() => {
        // 401 is handled globally; other errors (server down) simply show the login page
      })
      .finally(() => {
        if (!controller.signal.aborted) setBooting(false);
      });
    return () => controller.abort();
  }, []);

  // Log out automatically when the token expires
  useEffect(() => {
    if (!user) return undefined;
    const expiry = getTokenExpiry(tokenStorage.get() || "");
    if (!expiry) return undefined;
    const timer = setTimeout(() => {
      logout();
      setNotice("Your session expired. Please sign in again.");
    }, Math.max(expiry * 1000 - Date.now(), 0));
    return () => clearTimeout(timer);
  }, [user, logout]);

  const login = useCallback(async (email, password) => {
    const data = await authService.login(email, password);
    if (data.user.role !== "admin") {
      // Nothing is stored for non-admin accounts
      throw new ApiError(403, "NOT_ADMIN", "This dashboard is for admin accounts only.");
    }
    tokenStorage.set(data.access_token);
    setNotice(null);
    setUser(data.user);
  }, []);

  const value = useMemo(
    () => ({ user, booting, notice, login, logout }),
    [user, booting, notice, login, logout]
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}