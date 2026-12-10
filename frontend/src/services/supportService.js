import { request } from "./api";

export const supportService = {
  // Admin: list tickets
  list: (params, signal) =>
    request("/support/admin/tickets", {
      params,
      signal,
    }),

  // Admin: update ticket
  update: (id, body) =>
    request(`/support/admin/tickets/${id}`, {
      method: "PATCH",
      body,
    }),

  // Admin: complete return
  completeReturn: (id, body) =>
    request(
      `/support/admin/tickets/${id}/complete-return`,
      {
        method: "POST",
        body,
      }
    ),

  // Customer: get latest return request
  getMyOrderReturn: (orderId, signal) =>
    request(`/support/my/order/${orderId}/return`, {
      signal,
    }),
};