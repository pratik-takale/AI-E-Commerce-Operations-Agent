
import { request } from "./api";

export const paymentService = {
  checkout(body) {
    return request("/payments/checkout", {
      method: "POST",
      body,
    });
  },

  verify(body) {
    return request("/payments/verify", {
      method: "POST",
      body,
    });
  },

  get(paymentId) {
    return request(`/payments/${paymentId}`);
  },

  // Admin: get payments by order ID
  getByOrder(orderId, signal) {
    return request(`/payments/admin/order/${orderId}`, {
      signal,
    });
  },

  // Admin: confirm COD payment collection
  confirmCod(paymentId) {
    return request(`/payments/${paymentId}/cod/confirm`, {
      method: "POST",
    });
  },

  // Admin: initiate Razorpay refund
  refund(paymentId, body) {
    return request(`/payments/${paymentId}/refund`, {
      method: "POST",
      body,
    });
  },

  // Admin: verify Razorpay refund status
  refreshRefund(paymentId) {
    return request(`/payments/${paymentId}/refund/refresh`, {
      method: "POST",
    });
  },

  // Admin: record manual COD refund
  refundCod(paymentId, body) {
    return request(`/payments/${paymentId}/cod/refund`, {
      method: "POST",
      body,
    });
  },
// Customer: get payment records for own order
getMyOrderPayments(orderId, signal) {
  return request(`/payments/my/order/${orderId}`, {
    signal,
  });
},
};
