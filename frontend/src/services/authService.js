import { request } from "./api";

export const authService = {
  register: (name, email, password) =>
    request("/auth/register", {
      method: "POST",
      body: { name, email, password },
      auth: false,
    }),

  login: (email, password) =>
    request("/auth/login", {
      method: "POST",
      body: { email, password },
      auth: false,
    }),

  me: (signal) => request("/auth/me", { signal }),
};