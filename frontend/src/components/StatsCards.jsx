export default function StatsCards({ stats }) {
  const show = (value) => (value === undefined ? "…" : value.toLocaleString());
  return (
    <div className="stats">
      <div className="card stat">
        <span className="stat-label">Total companies</span>
        <span className="stat-value">{show(stats?.total_companies)}</span>
      </div>
      <div className="card stat">
        <span className="stat-label">Total emails</span>
        <span className="stat-value">{show(stats?.total_emails)}</span>
      </div>
    </div>
  );
}
