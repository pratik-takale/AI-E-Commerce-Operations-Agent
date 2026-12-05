import { useState } from "react";
import DataTable from "../components/DataTable";
import ErrorMessage from "../components/ErrorMessage";
import FormField from "../components/FormField";
import Modal from "../components/Modal";
import PageHeader from "../components/PageHeader";
import Pagination from "../components/Pagination";
import StatusBadge from "../components/StatusBadge";
import { useToast } from "../context/ToastContext";
import { useDebounce } from "../hooks/useDebounce";
import { useFetch } from "../hooks/useFetch";
import { adminService } from "../services/adminService";
import { inventoryService } from "../services/inventoryService";
import { PAGE_SIZE } from "../utils/constants";
import { formatDate } from "../utils/format";

function StockForm({ item, onClose, onSaved }) {
  const toast = useToast();
  const [quantity, setQuantity] = useState(String(item.quantity));
  const [reorder, setReorder] = useState(String(item.reorder_level));
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState(null);
  const [saving, setSaving] = useState(false);

  async function submit(event) {
    event.preventDefault();
    const found = {};
    if (!/^\d+$/.test(quantity)) found.quantity = "Enter a whole number (0 or more)";
    if (!/^\d+$/.test(reorder)) found.reorder = "Enter a whole number (0 or more)";
    setErrors(found);
    if (Object.keys(found).length) return;

    // Send only what changed
    const body = {};
    if (Number(quantity) !== item.quantity) body.quantity = Number(quantity);
    if (Number(reorder) !== item.reorder_level) body.reorder_level = Number(reorder);
    if (!Object.keys(body).length) {
      onClose();
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      await inventoryService.update(item.product_id, body);
      toast.success("Stock updated");
      onSaved();
    } catch (err) {
      setFormError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      title={`Update stock: ${item.name}`}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn" onClick={onClose} disabled={saving}>Cancel</button>
          <button type="submit" form="stock-form" className="btn btn-primary" disabled={saving}>{saving ? "Saving..." : "Save"}</button>
        </>
      }
    >
      <form id="stock-form" onSubmit={submit} noValidate>
        <ErrorMessage error={formError} />
        <div className="form-row">
          <FormField label="Quantity" error={errors.quantity}>
            <input type="number" min="0" step="1" value={quantity} onChange={(e) => setQuantity(e.target.value)} autoFocus />
          </FormField>
          <FormField label="Reorder level" error={errors.reorder} hint="Low-stock warning at or below this">
            <input type="number" min="0" step="1" value={reorder} onChange={(e) => setReorder(e.target.value)} />
          </FormField>
        </div>
      </form>
    </Modal>
  );
}

export default function InventoryPage() {
  const [search, setSearch] = useState("");
  const [stock, setStock] = useState("");
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState(null);
  const q = useDebounce(search.trim(), 400);

  const { data, loading, error, reload } = useFetch(
    (signal) => adminService.inventory({ q, stock, page, page_size: PAGE_SIZE }, signal),
    [q, stock, page]
  );

  const columns = [
    { key: "name", header: "Product", render: (i) => <strong>{i.name}</strong> },
    { key: "category", header: "Category" },
    { key: "quantity", header: "Quantity", className: "num" },
    { key: "reorder_level", header: "Reorder level", className: "num" },
    { key: "status", header: "Status", render: (i) => <StatusBadge value={i.status} /> },
    { key: "updated_at", header: "Updated", render: (i) => formatDate(i.updated_at) },
    { key: "actions", header: "", className: "actions", render: (i) => <button type="button" className="btn btn-small" onClick={() => setEditing(i)}>Update</button> },
  ];

  return (
    <>
      <PageHeader title="Inventory" subtitle="Stock levels and reorder warnings" />
      <div className="toolbar">
        <input className="search" placeholder="Search by product name" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
        <select value={stock} onChange={(e) => { setStock(e.target.value); setPage(1); }}>
          <option value="">All stock levels</option>
          <option value="ok">In stock</option>
          <option value="low">Low stock</option>
          <option value="out">Out of stock</option>
        </select>
      </div>
      <ErrorMessage error={error} onRetry={reload} />
      <DataTable columns={columns} rows={data?.items || []} rowKey="product_id" loading={loading} emptyText="No products match your filters" />
      {data && <Pagination page={data.page} totalPages={data.total_pages} total={data.total} onChange={setPage} />}
      {editing && <StockForm item={editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); reload(); }} />}
    </>
  );
}