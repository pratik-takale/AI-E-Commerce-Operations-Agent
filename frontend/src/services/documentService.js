import { request } from "./api";

export const documentService = {
  list: (signal) => request("/documents", { signal }),
  upload: (form) => request("/documents/upload", { method: "POST", form }),
  remove: (docId) => request(`/documents/${docId}`, { method: "DELETE" }),
  search: (body) => request("/documents/search", { method: "POST", body }),
  ask: (question) => request("/documents/ask", { method: "POST", body: { question } }),
};