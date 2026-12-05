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
      .then((me) => setUser(me))
      .catch(() => {
        // 401 is handled globally; other errors (server down) simply show a signed-out state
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

  // requiredRole: pass "admin" on the admin login page. Nothing is stored for other roles.
  const login = useCallback(async (email, password, requiredRole = null) => {
    const data = await authService.login(email, password);
    if (requiredRole && data.user.role !== requiredRole) {
      throw new ApiError(403, "WRONG_ROLE", "This page is for admin accounts only.");
    }
    tokenStorage.set(data.access_token);
    setNotice(null);
    setUser(data.user);
    return data.user;
  }, []);

  const register = useCallback(
    async (name, email, password) => {
      await authService.register(name, email, password);
      return login(email, password);
    },
    [login]
  );

  const value = useMemo(
    () => ({ user, booting, notice, login, register, logout }),
    [user, booting, notice, login, register, logout]
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}