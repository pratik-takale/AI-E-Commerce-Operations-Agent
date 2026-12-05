import { request } from "./api";

export const chatService = {
  send: (sessionId, message) =>
    request("/chat/message", { method: "POST", body: { session_id: sessionId || null, message } }),
  conversations: (params, signal) => request("/chat/conversations", { params, signal }),
  messages: (sessionId, params, signal) =>
    request(`/chat/conversations/${sessionId}/messages`, { params, signal }),
  remove: (sessionId) => request(`/chat/conversations/${sessionId}`, { method: "DELETE" }),
};