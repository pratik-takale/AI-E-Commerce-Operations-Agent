import { request } from "./api";

export const monitoringService = {
  summary: (params, signal) => request("/admin/monitoring/summary", { params, signal }),
  logs: (params, signal) => request("/admin/monitoring/logs", { params, signal }),
};