import { request } from "./api";

export const inventoryService = {
  update: (productId, body) => request(`/inventory/${productId}`, { method: "PATCH", body }),
};