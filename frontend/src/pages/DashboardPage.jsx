import { Link } from "react-router-dom";
import DataTable from "../components/DataTable";
import ErrorMessage from "../components/ErrorMessage";
import PageHeader from "../components/PageHeader";
import Spinner from "../components/Spinner";
import StatCard from "../components/StatCard";
import StatusBadge from "../components/StatusBadge";
import { useFetch } from "../hooks/useFetch";
import { adminService } from "../services/adminService";
import { formatCurrency, formatDate, formatNumber } from "../utils/format";
import { ORDER_STATUSES } from "../utils/constants";

export default function DashboardPage() {
  const { data, loading, error, reload } = useFetch(async (signal) => {
    const [stats, orders] = await Promise.all([
      adminService.stats(signal),
      adminService.orders({ page: 1, page_size: 5 }, signal),
    ]);
    return { stats, orders };
  }, []);

  if (loading && !data) return <Spinner label="Loading dashboard..." />;
  if (error && !data) return <ErrorMessage error={error} onRetry={reload} />;

  const { stats, orders } = data;
  const maxCount = Math.max(1, ...Object.values(stats.orders_by_status));

  const columns = [
    { key: "id", header: "Order", render: (o) => `#${o.id}` },
    { key: "customer", header: "Customer", render: (o) => o.customer_name },
    { key: "total", header: "Total", render: (o) => formatCurrency(o.total_amount) },
    { key: "status", header: "Status", render: (o) => <StatusBadge value={o.status} /> },
    { key: "created", header: "Placed", render: (o) => formatDate(o.created_at) },
  ];

  return (
    <>
      <PageHeader
        title="Dashboard"
        subtitle="Business overview"
        actions={<button type="button" className="btn" onClick={reload} disabled={loading}>{loading ? "Refreshing..." : "Refresh"}</button>}
      />
      <ErrorMessage error={error} onRetry={reload} />

      <div className="grid-cards">
        <StatCard label="Revenue" value={formatCurrency(stats.total_revenue)} hint="All orders except cancelled" tone="primary" />
        <StatCard label="Orders" value={formatNumber(stats.orders_total)} hint={`${stats.orders_last_24h} in the last 24 hours`} />
        <StatCard label="Customers" value={formatNumber(stats.customers_total)} />
        <StatCard label="Products" value={formatNumber(stats.products_total)} />
        <StatCard label="Low stock" value={formatNumber(stats.low_stock_count)} hint="At or below reorder level" tone={stats.low_stock_count ? "warn" : "default"} />
        <StatCard label="Out of stock" value={formatNumber(stats.out_of_stock_count)} tone={stats.out_of_stock_count ? "danger" : "default"} />
        <StatCard label="Active tickets" value={formatNumber(stats.active_tickets)} hint={`${stats.high_priority_active_tickets} high priority`} tone={stats.high_priority_active_tickets ? "danger" : "default"} />
        <StatCard label="Pending cancellations" value={formatNumber(stats.pending_cancellations)} hint="Need admin action" tone={stats.pending_cancellations ? "warn" : "default"} />
      </div>

      <div className="two-col">
        <section className="card">
          <h2>Orders by status</h2>
          <div className="bars">
            {ORDER_STATUSES.map((status) => (
              <div className="bar-row" key={status}>
                <span className="bar-label"><StatusBadge value={status} /></span>
                <div className="bar-track">
                  <div className="bar-fill" style={{ width: `${(stats.orders_by_status[status] / maxCount) * 100}%` }} />
                </div>
                <span className="bar-count">{stats.orders_by_status[status]}</span>
              </div>
            ))}
          </div>
        </section>

        <section className="card">
          <div className="card-title-row">
            <h2>Recent orders</h2>
            <Link to="/admin/orders">View all</Link>
          </div>
          <DataTable columns={columns} rows={orders.items} rowKey="id" emptyText="No orders yet" />
        </section>
      </div>
    </>
  );
}