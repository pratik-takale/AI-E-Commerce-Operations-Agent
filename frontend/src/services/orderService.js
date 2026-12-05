import { request } from "./api";

export const orderService = {
  get: (id, signal) => request(`/orders/${id}`, { signal }),
  updateStatus: (id, status) => request(`/orders/${id}/status`, { method: "PATCH", body: { status } }),
};