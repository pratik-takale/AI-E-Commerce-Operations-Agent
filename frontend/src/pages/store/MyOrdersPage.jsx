import { useState } from "react";
import { Link } from "react-router-dom";
import DataTable from "../../components/DataTable";
import ErrorMessage from "../../components/ErrorMessage";
import FormField from "../../components/FormField";
import Modal from "../../components/Modal";
import Pagination from "../../components/Pagination";
import Spinner from "../../components/Spinner";
import StatusBadge from "../../components/StatusBadge";
import { useToast } from "../../context/ToastContext";
import { useFetch } from "../../hooks/useFetch";
import { orderService } from "../../services/orderService";
import { formatCurrency, formatDate } from "../../utils/format";

function OrderDetail({ orderId, onClose, onChanged }) {
  const toast = useToast();
  const { data: order, loading, error, reload } = useFetch((signal) => orderService.get(orderId, signal), [orderId]);
  const [showCancel, setShowCancel] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState(null);

  const canTryCancel = order && !["delivered", "cancelled"].includes(order.status);

  async function cancel() {
    if (reason.trim().length < 3) {
      setFormError(new Error("Please enter a reason (at least 3 characters)."));
      return;
    }
    setBusy(true);
    setFormError(null);
    try {
      // The server decides: cancel now, or send a request to the admin (shipped orders)
      const result = await orderService.cancel(orderId, reason.trim());
      toast.success(result.message);
      setShowCancel(false);
      setReason("");
      reload();
      onChanged();
    } catch (err) {
      setFormError(err);
    } finally {
      setBusy(false);
    }
  }

  const columns = [
    { key: "product_name", header: "Product" },
    { key: "quantity", header: "Qty", className: "num" },
    { key: "unit_price", header: "Price", className: "num", render: (i) => formatCurrency(i.unit_price) },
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
            <div><dt>Placed</dt><dd>{formatDate(order.created_at)}</dd></div>
            <div><dt>Total</dt><dd><strong>{formatCurrency(order.total_amount)}</strong></dd></div>
            <div className="full"><dt>Delivery address</dt><dd>{order.shipping_address || "-"}</dd></div>
          </dl>
          <DataTable columns={columns} rows={order.items} rowKey="product_id" />

          {order.status === "delivered" && (
            <p className="alert alert-info">Delivered orders cannot be cancelled. Ask the AI assistant: "return order #{orderId}".</p>
          )}
          {canTryCancel && !showCancel && (
            <button type="button" className="btn btn-danger-outline" onClick={() => setShowCancel(true)}>Cancel this order</button>
          )}
          {canTryCancel && showCancel && (
            <div className="status-box">
              <ErrorMessage error={formError} />
              <FormField label="Reason for cancellation" hint="Shipped orders need approval from our team">
                <textarea rows={3} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />
              </FormField>
              <div className="inline-form">
                <button type="button" className="btn btn-danger" onClick={cancel} disabled={busy}>{busy ? "Please wait..." : "Confirm cancellation"}</button>
                <button type="button" className="btn" onClick={() => setShowCancel(false)} disabled={busy}>Keep order</button>
              </div>
            </div>
          )}
        </>
      )}
    </Modal>
  );
}

export default function MyOrdersPage() {
  const [page, setPage] = useState(1);
  const [selectedId, setSelectedId] = useState(null);
  const { data, loading, error, reload } = useFetch((signal) => orderService.my({ page, page_size: 10 }, signal), [page]);

  const columns = [
    { key: "id", header: "Order", render: (o) => <strong>#{o.id}</strong> },
    { key: "created_at", header: "Placed", render: (o) => formatDate(o.created_at) },
    { key: "item_count", header: "Items", className: "num" },
    { key: "total_amount", header: "Total", className: "num", render: (o) => formatCurrency(o.total_amount) },
    { key: "status", header: "Status", render: (o) => <StatusBadge value={o.status} /> },
  ];

  return (
    <>
      <h1>My orders</h1>
      <ErrorMessage error={error} onRetry={reload} />
      <DataTable columns={columns} rows={data?.items || []} rowKey="id" loading={loading} onRowClick={(o) => setSelectedId(o.id)}
        emptyText="You have no orders yet" />
      {data && <Pagination page={data.page} totalPages={data.total_pages} total={data.total} onChange={setPage} />}
      {data && data.total === 0 && <p><Link to="/products">Start shopping</Link></p>}
      {selectedId && <OrderDetail orderId={selectedId} onClose={() => setSelectedId(null)} onChanged={reload} />}
    </>
  );
}