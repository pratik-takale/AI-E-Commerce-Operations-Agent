import { request } from "./api";

export const supportService = {
  list: (params, signal) => request("/support/admin/tickets", { params, signal }),
  update: (id, body) => request(`/support/admin/tickets/${id}`, { method: "PATCH", body }),
};