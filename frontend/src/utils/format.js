const currency = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 2,
});

export const formatCurrency = (value) => currency.format(Number(value || 0));

export function formatDate(value) {
  if (!value) return "-";
  return new Date(value).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}

export const formatNumber = (value) => Number(value || 0).toLocaleString("en-IN");

export const humanize = (value) => String(value || "").replace(/_/g, " ");