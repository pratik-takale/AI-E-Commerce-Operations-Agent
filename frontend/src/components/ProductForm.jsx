import { useRef, useState } from "react";
import { useToast } from "../context/ToastContext";
import { mediaUrl } from "../services/api";
import { productService } from "../services/productService";
import ErrorMessage from "./ErrorMessage";
import FormField from "./FormField";
import Modal from "./Modal";

const IMAGE_TYPES = ["image/png", "image/jpeg", "image/webp"];
const MAX_IMAGE_BYTES = 2 * 1024 * 1024;   // same limit as the backend
const MAX_SPECS = 30;
const MAX_HIGHLIGHTS = 10;
const IMAGE_URL_RE = /^(https?:\/\/|\/[^/])/;
const isInt = (value) => /^\d+$/.test(value);

function toForm(product) {
  if (!product) {
    return {
      name: "", description: "", price: "", mrp: "", category: "", subcategory: "", brand: "",
      warranty_months: "", initial_stock: "0", reorder_level: "10", image_url: "",
    };
  }
  return {
    name: product.name,
    description: product.description,
    price: String(product.price),
    mrp: product.mrp != null ? String(product.mrp) : "",
    category: product.category,
    subcategory: product.subcategory || "",
    brand: product.brand || "",
    warranty_months: product.warranty_months != null ? String(product.warranty_months) : "",
    initial_stock: "0",
    reorder_level: "10",
    image_url: product.image_url || "",
  };
}

function validate(form, specs, highlights, isEdit) {
  const e = {};
  const name = form.name.trim();
  if (name.length < 2 || name.length > 200) e.name = "Name must be 2 to 200 characters";
  if (form.description.trim().length < 5) e.description = "Description must be at least 5 characters";

  const price = Number(form.price);
  if (form.price.trim() === "" || !Number.isFinite(price) || price < 0) e.price = "Enter a valid price (0 or more)";
  if (form.mrp.trim() !== "") {
    const mrp = Number(form.mrp);
    if (!Number.isFinite(mrp) || mrp < 0) e.mrp = "Enter a valid MRP";
    else if (!e.price && mrp < price) e.mrp = "MRP cannot be lower than the price";
  }

  const category = form.category.trim();
  if (category.length < 2 || category.length > 100) e.category = "Category must be 2 to 100 characters";
  if (form.brand.trim().length > 100) e.brand = "Brand can have at most 100 characters";
  if (form.subcategory.trim().length > 100) e.subcategory = "Type can have at most 100 characters";
  if (form.warranty_months.trim() !== "" && (!isInt(form.warranty_months.trim()) || Number(form.warranty_months) > 120)) {
    e.warranty_months = "Whole number of months, 0 to 120";
  }

  const image = form.image_url.trim();
  if (image && (!IMAGE_URL_RE.test(image) || image.length > 500)) {
    e.image_url = "Use an https:// link or upload a file";
  }

  if (!isEdit) {
    if (!isInt(form.initial_stock.trim())) e.initial_stock = "Whole number (0 or more)";
    if (!isInt(form.reorder_level.trim())) e.reorder_level = "Whole number (0 or more)";
  }

  const filled = specs.filter((r) => r.key.trim() || r.value.trim());
  if (filled.length > MAX_SPECS) e.specs = `At most ${MAX_SPECS} specifications`;
  else if (filled.some((r) => !r.key.trim() || !r.value.trim())) e.specs = "Every specification needs a name and a value";
  else if (filled.some((r) => r.key.trim().length > 60 || r.value.trim().length > 200)) {
    e.specs = "Names can have 60 characters and values 200 characters";
  } else if (new Set(filled.map((r) => r.key.trim().toLowerCase())).size !== filled.length) {
    e.specs = "Specification names must be different";
  }

  const lines = highlights.map((h) => h.text.trim()).filter(Boolean);
  if (lines.length > MAX_HIGHLIGHTS) e.highlights = `At most ${MAX_HIGHLIGHTS} highlights`;
  else if (lines.some((t) => t.length > 200)) e.highlights = "Each highlight can have 200 characters";
  return e;
}

export default function ProductForm({ product, categories, onClose, onSaved }) {
  const toast = useToast();
  const isEdit = Boolean(product);
  const nextId = useRef(1000);
  const newId = () => (nextId.current += 1);

  const [form, setForm] = useState(() => toForm(product));
  const [specs, setSpecs] = useState(() =>
    Object.entries(product?.specs || {}).map(([key, value], index) => ({ id: index, key, value }))
  );
  const [highlights, setHighlights] = useState(() =>
    (product?.highlights || []).map((text, index) => ({ id: index, text }))
  );
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState(null);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [previewBroken, setPreviewBroken] = useState(false);

  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));

  async function pickImage(event) {
    const file = event.target.files?.[0];
    event.target.value = "";            // lets the admin choose the same file again
    if (!file) return;
    if (!IMAGE_TYPES.includes(file.type)) {
      setErrors((x) => ({ ...x, image_url: "Only PNG, JPEG and WebP images are allowed" }));
      return;
    }
    if (file.size > MAX_IMAGE_BYTES) {
      setErrors((x) => ({ ...x, image_url: "The image must be 2 MB or smaller" }));
      return;
    }
    setUploading(true);
    setErrors((x) => ({ ...x, image_url: undefined }));
    try {
      const result = await productService.uploadImage(file);
      setForm((f) => ({ ...f, image_url: result.url }));
      setPreviewBroken(false);
    } catch (err) {
      setErrors((x) => ({ ...x, image_url: err.message }));
    } finally {
      setUploading(false);
    }
  }

  async function submit(event) {
    event.preventDefault();
    const found = validate(form, specs, highlights, isEdit);
    setErrors(found);
    if (Object.keys(found).length) return;

    // Optional fields are sent as null when empty: on update this clears them on the server
    const optionalText = (value) => value.trim() || null;
    const optionalNumber = (value) => (value.trim() === "" ? null : Number(value));
    const body = {
      name: form.name.trim(),
      description: form.description.trim(),
      price: Number(form.price),
      category: form.category.trim(),
      brand: optionalText(form.brand),
      subcategory: optionalText(form.subcategory),
      image_url: optionalText(form.image_url),
      mrp: optionalNumber(form.mrp),
      warranty_months: optionalNumber(form.warranty_months),
      specs: Object.fromEntries(
        specs.filter((r) => r.key.trim() && r.value.trim()).map((r) => [r.key.trim(), r.value.trim()])
      ),
      highlights: highlights.map((h) => h.text.trim()).filter(Boolean),
    };
    if (!isEdit) {
      body.initial_stock = Number(form.initial_stock);
      body.reorder_level = Number(form.reorder_level);
    }

    setSaving(true);
    setFormError(null);
    try {
      if (isEdit) await productService.update(product.id, body);
      else await productService.create(body);
      toast.success(isEdit ? "Product updated" : "Product created");
      onSaved();
    } catch (err) {
      setFormError(err);
    } finally {
      setSaving(false);
    }
  }

  const imagePath = form.image_url.trim();

  return (
    <Modal
      title={isEdit ? `Edit product #${product.id}` : "Add product"}
      onClose={onClose}
      wide
      footer={
        <>
          <button type="button" className="btn" onClick={onClose} disabled={saving}>Cancel</button>
          <button type="submit" form="product-form" className="btn btn-primary" disabled={saving || uploading}>
            {saving ? "Saving..." : "Save"}
          </button>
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
          <FormField label="Brand" error={errors.brand}>
            <input value={form.brand} onChange={set("brand")} maxLength={100} />
          </FormField>
          <FormField label="Category" error={errors.category}>
            <input list="category-list" value={form.category} onChange={set("category")} />
            <datalist id="category-list">{categories.map((c) => <option key={c} value={c} />)}</datalist>
          </FormField>
        </div>
        <div className="form-row">
          <FormField label="Type (subcategory)" error={errors.subcategory} hint="Example: Earbuds, Chargers">
            <input value={form.subcategory} onChange={set("subcategory")} maxLength={100} />
          </FormField>
          <FormField label="Warranty (months)" error={errors.warranty_months}>
            <input type="number" min="0" max="120" step="1" value={form.warranty_months} onChange={set("warranty_months")} />
          </FormField>
        </div>
        <div className="form-row">
          <FormField label="Selling price (INR)" error={errors.price}>
            <input type="number" min="0" step="0.01" value={form.price} onChange={set("price")} />
          </FormField>
          <FormField label="MRP (INR)" error={errors.mrp} hint="Shown struck through; the discount is calculated from it">
            <input type="number" min="0" step="0.01" value={form.mrp} onChange={set("mrp")} />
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

        <div className="form-section">Image</div>
        <div className="img-pick">
          {imagePath && !previewBroken ? (
            <img className="img-preview" src={mediaUrl(imagePath)} alt="Product preview" onError={() => setPreviewBroken(true)} />
          ) : (
            <div className="img-preview">{imagePath ? "Cannot load" : "No image"}</div>
          )}
          <div className="img-actions">
            <input type="file" accept="image/png,image/jpeg,image/webp" onChange={pickImage} disabled={uploading} aria-label="Upload product image" />
            <p className="muted small">PNG, JPEG or WebP, up to 2 MB. Use only images you own or that are licensed for use.</p>
            {uploading && <p className="muted small">Uploading...</p>}
            {imagePath && (
              <button type="button" className="btn btn-small" onClick={() => { setForm((f) => ({ ...f, image_url: "" })); setPreviewBroken(false); }}>
                Remove image
              </button>
            )}
          </div>
        </div>
        <FormField label="Or paste an image link" error={errors.image_url} hint="https://... (a stored image shows as /media/...)">
          <input value={form.image_url} onChange={(e) => { set("image_url")(e); setPreviewBroken(false); }} maxLength={500} />
        </FormField>

        <div className="form-section">Specifications</div>
        {specs.map((row) => (
          <div className="kv-row" key={row.id}>
            <input placeholder="Name (RAM)" value={row.key} aria-label="Specification name"
              onChange={(e) => setSpecs((list) => list.map((r) => (r.id === row.id ? { ...r, key: e.target.value } : r)))} />
            <input placeholder="Value (8 GB)" value={row.value} aria-label="Specification value"
              onChange={(e) => setSpecs((list) => list.map((r) => (r.id === row.id ? { ...r, value: e.target.value } : r)))} />
            <button type="button" className="icon-btn" aria-label="Remove specification" onClick={() => setSpecs((list) => list.filter((r) => r.id !== row.id))}>x</button>
          </div>
        ))}
        {errors.specs && <p className="field-error">{errors.specs}</p>}
        <button type="button" className="btn btn-small" disabled={specs.length >= MAX_SPECS}
          onClick={() => setSpecs((list) => [...list, { id: newId(), key: "", value: "" }])}>Add specification</button>

        <div className="form-section">Highlights</div>
        {highlights.map((row) => (
          <div className="hl-row" key={row.id}>
            <input placeholder="Short selling point" value={row.text} aria-label="Highlight" maxLength={200}
              onChange={(e) => setHighlights((list) => list.map((h) => (h.id === row.id ? { ...h, text: e.target.value } : h)))} />
            <button type="button" className="icon-btn" aria-label="Remove highlight" onClick={() => setHighlights((list) => list.filter((h) => h.id !== row.id))}>x</button>
          </div>
        ))}
        {errors.highlights && <p className="field-error">{errors.highlights}</p>}
        <button type="button" className="btn btn-small" disabled={highlights.length >= MAX_HIGHLIGHTS}
          onClick={() => setHighlights((list) => [...list, { id: newId(), text: "" }])}>Add highlight</button>
      </form>
    </Modal>
  );
}