const BASE_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
const API = `${BASE_URL}/api/v1`;
const TOKEN_KEY = "access_token";

export const tokenStorage = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};
// Uploaded images are stored on the backend and referenced as /media/...; other URLs stay as they are
export const mediaUrl = (url) => (url && url.startsWith("/media/") ? `${BASE_URL}${url}` : url);

export class ApiError extends Error {
  constructor(status, code, message, details = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

// Called when the server says the token is missing, invalid or expired
let onUnauthorized = null;
export function setUnauthorizedHandler(handler) {
  onUnauthorized = handler;
}

function buildQuery(params) {
  if (!params) return "";
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") search.append(key, String(value));
  });
  const text = search.toString();
  return text ? `?${text}` : "";
}

// The backend returns errors in three shapes: string, {code, message} and a list (422)
function parseError(status, body) {
  const detail = body && body.detail;
  if (typeof detail === "string") return new ApiError(status, "ERROR", detail);
  if (Array.isArray(detail)) {
    const message = detail
      .map((item) => {
        const field = (item.loc || []).filter((p) => !["body", "query", "path"].includes(p)).join(".");
        return field ? `${field}: ${item.msg}` : item.msg;
      })
      .join("; ");
    return new ApiError(status, "VALIDATION_ERROR", message || "Invalid input");
  }
  if (detail && typeof detail === "object") {
    return new ApiError(status, detail.code || "ERROR", detail.message || "Request failed", detail);
  }
  return new ApiError(status, "ERROR", `Request failed (${status})`);
}
export async function request(path, { method = "GET", params, body, form, auth = true, signal } = {}) {
  const headers = { Accept: "application/json" };

  if (auth) {
    const token = tokenStorage.get();
    if (token) headers.Authorization = `Bearer ${token}`;
  }

  let payload;
  if (form !== undefined) {
    payload = form; // multipart: the browser sets the Content-Type header, including the boundary
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(`${API}${path}${buildQuery(params)}`, { method, headers, body: payload, signal });
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new ApiError(0, "NETWORK_ERROR", "Cannot reach the server. Check that the backend is running.");
  }

  if (response.status === 204) return null;

  let data = null;
  try {
    data = await response.json();
  } catch {
    // body is not JSON
  }

  if (!response.ok) {
    const error = parseError(response.status, data);
    if (response.status === 401 && auth) {
      tokenStorage.clear();
      if (onUnauthorized) onUnauthorized();
    }
    throw error;
  }
  return data;
}
