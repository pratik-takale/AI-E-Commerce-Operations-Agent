import { request } from "./api";

export const authService = {
  login: (email, password) =>
    request("/auth/login", { method: "POST", body: { email, password }, auth: false }),
  me: (signal) => request("/auth/me", { signal }),
};