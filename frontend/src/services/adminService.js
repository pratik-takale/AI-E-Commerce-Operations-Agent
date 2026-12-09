import { request } from "./api";

export const adminService = {
  stats: (signal) => request("/admin/stats", { signal }),
  orders: (params, signal) => request("/admin/orders", { params, signal }),
  customers: (params, signal) => request("/admin/customers", { params, signal }),
  inventory: (params, signal) => request("/admin/inventory", { params, signal }),
  categories: (signal) => request("/admin/categories", { signal }),
    reindexProducts: (force = false) =>
    request("/admin/reindex-products", { method: "POST", params: force ? { force: true } : undefined }),
};