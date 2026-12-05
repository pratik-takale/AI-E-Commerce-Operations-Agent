import { request } from "./api";

export const productService = {
  list: (params, signal) => request("/products", { params, signal }),
  get: (id, signal) => request(`/products/${id}`, { signal }),
  related: (id, signal) => request(`/products/${id}/related`, { signal }),
  facets: (params, signal) => request("/products/facets", { params, signal }),
  create: (body) => request("/products", { method: "POST", body }),
  update: (id, body) => request(`/products/${id}`, { method: "PUT", body }),
  remove: (id) => request(`/products/${id}`, { method: "DELETE" }),
};