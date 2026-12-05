import { useState } from "react";
import ConfirmDialog from "../components/ConfirmDialog";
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
import { productService } from "../services/productService";
import { PAGE_SIZE } from "../utils/constants";
import { formatCurrency } from "../utils/format";

const EMPTY_FORM = { name: "", description: "", price: "", category: "", initial_stock: "0", reorder_level: "10" };

function validate(form, isEdit) {
  const errors = {};
  if (form.name.trim().length < 2) errors.name = "Name must be at least 2 characters";
  else if (form.name.trim().length > 200) errors.name = "Name can have at most 200 characters";
  if (form.description.trim().length < 5) errors.description = "Description must be at least 5 characters";
  const price = Number(form.price);
  if (form.price === "" || !Number.isFinite(price) || price < 0) errors.price = "Enter a valid price (0 or more)";
  if (form.category.trim().length < 2) errors.category = "Category must be at least 2 characters";
  if (!isEdit) {
    if (!/^\d+$/.test(form.initial_stock)) errors.initial_stock = "Enter a whole number (0 or more)";
    if (!/^\d+$/.test(form.reorder_level)) errors.reorder_level = "Enter a whole number (0 or more)";
  }
  return errors;
}

function ProductForm({ product, categories, onClose, onSaved }) {
  const toast = useToast();
  const isEdit = Boolean(product);
  const [form, setForm] = useState(
    isEdit
      ? { ...EMPTY_FORM, name: product.name, description: product.description, price: String(product.price), category: product.category }
      : EMPTY_FORM
  );
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState(null);
  const [saving, setSaving] = useState(false);

  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));

  async function submit(event) {
    event.preventDefault();
    const found = validate(form, isEdit);
    setErrors(found);
    if (Object.keys(found).length) return;

    const base = {
      name: form.name.trim(),
      description: form.description.trim(),
      price: Number(form.price),
      category: form.category.trim(),
    };
    setSaving(true);
    setFormError(null);
    try {
      if (isEdit) await productService.update(product.id, base);
      else await productService.create({ ...base, initial_stock: Number(form.initial_stock), reorder_level: Number(form.reorder_level) });
      toast.success(isEdit ? "Product updated" : "Product created");
      onSaved();
    } catch (err) {
      setFormError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      title={isEdit ? `Edit product #${product.id}` : "Add product"}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn" onClick={onClose} disabled={saving}>Cancel</button>
          <button type="submit" form="product-form" className="btn btn-primary" disabled={saving}>{saving ? "Saving..." : "Save"}</button>
        </>
      }
    >
      <form id="product-form" onSubmit={submit} noValidate>
        <ErrorMessage error={formError} />
        <FormField label="Name" error={errors.name}>
          <input value={form.name} onChange={set("name")} maxLength={200} autoFocus />
        </FormField>
        <FormField label="Description" error={errors.description}>
          <textarea rows={3} value={form.description} onChange={set("description")} />
        </FormField>
        <div className="form-row">
          <FormField label="Price (INR)" error={errors.price}>
            <input type="number" min="0" step="0.01" value={form.price} onChange={set("price")} />
          </FormField>
          <FormField label="Category" error={errors.category}>
            <input list="category-list" value={form.category} onChange={set("category")} />
            <datalist id="category-list">
              {categories.map((c) => <option key={c} value={c} />)}
            </datalist>
          </FormField>
        </div>
        {!isEdit && (
          <div className="form-row">
            <FormField label="Initial stock" error={errors.initial_stock}>
              <input type="number" min="0" step="1" value={form.initial_stock} onChange={set("initial_stock")} />
            </FormField>
            <FormField label="Reorder level" error={errors.reorder_level} hint="Low-stock warning at or below this">
              <input type="number" min="0" step="1" value={form.reorder_level} onChange={set("reorder_level")} />
            </FormField>
          </div>
        )}
        {isEdit && <p className="muted small">Change stock on the Inventory page.</p>}
      </form>
    </Modal>
  );
}

export default function ProductsPage() {
  const toast = useToast();
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState(null); // null = closed, {} = new, product = edit
  const [deleting, setDeleting] = useState(null);
  const [busy, setBusy] = useState(false);

  const q = useDebounce(search.trim(), 400);
  const searchTerm = q.length >= 2 ? q : ""; // the backend needs at least 2 characters

  const products = useFetch(
    (signal) => productService.list({ q: searchTerm, category, page, page_size: PAGE_SIZE }, signal),
    [searchTerm, category, page]
  );
  const categories = useFetch((signal) => adminService.categories(signal), []);

  async function confirmDelete() {
    setBusy(true);
    try {
      await productService.remove(deleting.id);
      toast.success("Product removed");
      setDeleting(null);
      products.reload();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  }

  const columns = [
    {
      key: "name", header: "Product",
      render: (p) => (
        <div>
          <strong>{p.name}</strong> {p.is_demo && <span className="badge badge-muted">demo</span>}
          <div className="muted small clamp">{p.description}</div>
        </div>
      ),
    },
    { key: "category", header: "Category" },
    { key: "price", header: "Price", className: "num", render: (p) => formatCurrency(p.price) },
    { key: "stock", header: "Stock", render: (p) => <><StatusBadge value={p.stock_status} /> <span className="muted">({p.quantity})</span></> },
    {
      key: "actions", header: "", className: "actions",
      render: (p) => (
        <>
          <button type="button" className="btn btn-small" onClick={() => setEditing(p)}>Edit</button>
          <button type="button" className="btn btn-small btn-danger-outline" onClick={() => setDeleting(p)}>Delete</button>
        </>
      ),
    },
  ];

  const data = products.data;
  return (
    <>
      <PageHeader
        title="Products"
        subtitle="Manage the catalog"
        actions={<button type="button" className="btn btn-primary" onClick={() => setEditing({})}>Add product</button>}
      />
      <div className="toolbar">
        <input className="search" placeholder="Search products (min 2 letters)" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
        <select value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }}>
          <option value="">All categories</option>
          {(categories.data || []).map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
      </div>
      <ErrorMessage error={products.error} onRetry={products.reload} />
      <DataTable columns={columns} rows={data?.items || []} rowKey="id" loading={products.loading} emptyText="No products match your filters" />
      {data && <Pagination page={data.page} totalPages={data.total_pages} total={data.total} onChange={setPage} />}

      {editing && (
        <ProductForm
          product={editing.id ? editing : null}
          categories={categories.data || []}
          onClose={() => setEditing(null)}
          onSaved={() => { setEditing(null); products.reload(); categories.reload(); }}
        />
      )}
      {deleting && (
        <ConfirmDialog
          title="Remove product"
          message={`Remove "${deleting.name}" from the catalog? It is hidden (soft delete) and existing orders are not affected.`}
          confirmLabel="Remove"
          danger
          busy={busy}
          onConfirm={confirmDelete}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  );
}