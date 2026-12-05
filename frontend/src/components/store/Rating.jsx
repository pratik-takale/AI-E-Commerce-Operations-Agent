import { formatNumber } from "../../utils/format";

export default function Rating({ value, count }) {
  if (value == null) return <span className="muted small">No ratings yet</span>;
  return (
    <span className="rating">
      <span className="stars" style={{ "--pct": `${(value / 5) * 100}%` }} aria-hidden="true">★★★★★</span>{" "}
      <strong>{value.toFixed(1)}</strong>
      {count > 0 && <span className="muted small"> ({formatNumber(count)})</span>}
    </span>
  );
}