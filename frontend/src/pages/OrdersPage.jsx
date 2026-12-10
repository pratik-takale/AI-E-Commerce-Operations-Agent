import { useState } from "react";
import DataTable from "../components/DataTable";
import ErrorMessage from "../components/ErrorMessage";
import Modal from "../components/Modal";
import PageHeader from "../components/PageHeader";
import Pagination from "../components/Pagination";
import Spinner from "../components/Spinner";
import StatusBadge from "../components/StatusBadge";
import { useToast } from "../context/ToastContext";
import { useDebounce } from "../hooks/useDebounce";
import { useFetch } from "../hooks/useFetch";
import { adminService } from "../services/adminService";
import { orderService } from "../services/orderService";
import { ORDER_STATUSES, ORDER_TRANSITIONS, PAGE_SIZE } from "../utils/constants";
import { formatCurrency, formatDate, humanize } from "../utils/format";
import PaymentPanel from "../components/PaymentPanel";
function OrderDetail({ orderId, onClose, onChanged }) {
  const toast = useToast();
  const { data: order, loading, error, reload } = useFetch((signal) => orderService.get(orderId, signal), [orderId]);
  const [next, setNext] = useState("");
  const [saving, setSaving] = useState(false);
  const options = order ? ORDER_TRANSITIONS[order.status] || [] : [];

  async function apply() {
    if (!next) return;
    setSaving(true);
    try {
      await orderService.updateStatus(orderId, next);
      toast.success(`Order #${orderId} is now ${humanize(next)}`);
      setNext("");
      reload();
      onChanged();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSaving(false);
    }
  }

  const itemColumns = [
    { key: "product_name", header: "Product" },
    { key: "quantity", header: "Qty", className: "num" },
    { key: "unit_price", header: "Unit price", className: "num", render: (i) => formatCurrency(i.unit_price) },
    { key: "line_total", header: "Total", className: "num", render: (i) => formatCurrency(i.line_total) },
  ];

  return (
    <Modal title={`Order #${orderId}`} onClose={onClose} wide>
      {loading && !order && <Spinner />}
      <ErrorMessage error={error} onRetry={reload} />
      {order && (
        <>
          <dl className="details">
            <div><dt>Status</dt><dd><StatusBadge value={order.status} /></dd></div>
            <div><dt>Customer</dt><dd>#{order.user_id}</dd></div>
            <div><dt>Placed</dt><dd>{formatDate(order.created_at)}</dd></div>
            <div><dt>Total</dt><dd><strong>{formatCurrency(order.total_amount)}</strong></dd></div>
            <div className="full"><dt>Shipping address</dt><dd>{order.shipping_address || "-"}</dd></div>
          </dl>
          <DataTable columns={itemColumns} rows={order.items} rowKey="product_id" />
          <PaymentPanel
  orderId={order.id}
  orderStatus={order.status}
  onChanged={() => {
    reload();
    onChanged();
  }}
/>

          <div className="status-box">
            <h3>Update status</h3>
            {options.length === 0 ? (
              <p className="muted">This order is {order.status}. No further changes are possible.</p>
            ) : (
              <>
                <div className="inline-form">
                  <select value={next} onChange={(e) => setNext(e.target.value)}>
                    <option value="">Choose next status</option>
                    {options.map((s) => <option key={s} value={s}>{humanize(s)}</option>)}
                  </select>
                  <button type="button" className="btn btn-primary" disabled={!next || saving} onClick={apply}>
                    {saving ? "Saving..." : "Update"}
                  </button>
                </div>
                {next === "cancelled" && (
                  <p className="alert alert-warn">Cancelling returns the items to stock and approves any pending cancellation request.</p>
                )}
              </>
            )}
          </div>
        </>
      )}
    </Modal>
  );
}

export default function OrdersPage() {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [selectedId, setSelectedId] = useState(null);
  const q = useDebounce(search.trim(), 400);

  const { data, loading, error, reload } = useFetch(
    (signal) => adminService.orders({ q, status, page, page_size: PAGE_SIZE }, signal),
    [q, status, page]
  );

  const columns = [
    { key: "id", header: "Order", render: (o) => <strong>#{o.id}</strong> },
    { key: "customer", header: "Customer", render: (o) => <div>{o.customer_name}<div className="muted small">{o.customer_email}</div></div> },
    { key: "item_count", header: "Items", className: "num" },
    { key: "total_amount", header: "Total", className: "num", render: (o) => formatCurrency(o.total_amount) },
    { key: "status", header: "Status", render: (o) => <StatusBadge value={o.status} /> },
    { key: "created_at", header: "Placed", render: (o) => formatDate(o.created_at) },
  ];

  return (
    <>
      <PageHeader title="Orders" subtitle="Track and update every order" />
      <div className="toolbar">
        <input className="search" placeholder="Search order #, customer name or email" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
        <select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
          <option value="">All statuses</option>
          {ORDER_STATUSES.map((s) => <option key={s} value={s}>{humanize(s)}</option>)}
        </select>
      </div>
      <ErrorMessage error={error} onRetry={reload} />
      <DataTable columns={columns} rows={data?.items || []} rowKey="id" loading={loading} onRowClick={(o) => setSelectedId(o.id)} emptyText="No orders match your filters" />
      {data && <Pagination page={data.page} totalPages={data.total_pages} total={data.total} onChange={setPage} />}
      {selectedId && <OrderDetail orderId={selectedId} onClose={() => setSelectedId(null)} onChanged={reload} />}
    </>
  );
}