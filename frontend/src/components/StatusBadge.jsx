import { humanize } from "../utils/format";

const TONES = {
  pending: "warn", confirmed: "info", processing: "info", shipped: "info",
  delivered: "ok", cancelled: "muted",
  open: "warn", in_progress: "info", pending_approval: "warn", approved: "ok",
  rejected: "danger", resolved: "ok", closed: "muted",
  high: "danger", medium: "warn", low: "muted",
  "In Stock": "ok", "Low Stock": "warn", "Out of Stock": "danger",
    success: "ok", error: "danger", timeout: "danger",
  needs_info: "info", needs_confirmation: "warn", skipped: "muted",
};

export default function StatusBadge({ value }) {
  return <span className={`badge badge-${TONES[value] || "muted"}`}>{humanize(value)}</span>;
}