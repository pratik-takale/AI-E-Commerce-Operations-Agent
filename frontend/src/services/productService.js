import { request } from "./api";

export const productService = {
  list: (params, signal) => request("/products", { params, signal }),
  create: (body) => request("/products", { method: "POST", body }),
  update: (id, body) => request(`/products/${id}`, { method: "PUT", body }),
  remove: (id) => request(`/products/${id}`, { method: "DELETE" }),
};