import { request } from "./api";

export const orderService = {
  get: (id, signal) => request(`/orders/${id}`, { signal }),
  my: (params, signal) => request("/orders/my", { params, signal }),
  create: (body) => request("/orders", { method: "POST", body }),
  cancel: (id, reason) => request(`/orders/${id}/cancel`, { method: "POST", body: { reason } }),
  updateStatus: (id, status) => request(`/orders/${id}/status`, { method: "PATCH", body: { status } }),
};