export default function StatCard({ label, value, hint, tone = "default" }) {
  return (
    <div className={`card stat-card tone-${tone}`}>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
      {hint && <div className="stat-hint">{hint}</div>}
    </div>
  );
}