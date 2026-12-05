import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import ErrorMessage from "../../components/ErrorMessage";
import FormField from "../../components/FormField";
import Spinner from "../../components/Spinner";
import PriceBlock from "../../components/store/PriceBlock";
import ProductImage from "../../components/store/ProductImage";
import { useAuth } from "../../context/AuthContext";
import { MAX_LINE_QTY, useCart } from "../../context/CartContext";
import { useToast } from "../../context/ToastContext";
import { useFetch } from "../../hooks/useFetch";
import { orderService } from "../../services/orderService";
import { productService } from "../../services/productService";
import { formatCurrency } from "../../utils/format";

export default function CartPage() {
  const { items, setQty, remove, clear } = useCart();
  const { user } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const [address, setAddress] = useState("");
  const [addressError, setAddressError] = useState("");
  const [placing, setPlacing] = useState(false);
  const [orderError, setOrderError] = useState(null);

  const ids = items.map((i) => i.id);
  // Fresh prices and stock for every cart line (changing a quantity does not refetch)
  const { data: lines, loading, error, reload } = useFetch(async (signal) => {
    const results = await Promise.allSettled(ids.map((id) => productService.get(id, signal)));
    return results.map((r, index) => ({ id: ids[index], product: r.status === "fulfilled" ? r.value : null }));
  }, [ids.join(",")]);

  if (items.length === 0) {
    return (
      <div className="card empty-state">
        <h2>Your cart is empty</h2>
        <Link className="btn btn-primary" to="/products">Continue shopping</Link>
      </div>
    );
  }
  if (loading && !lines) return <Spinner label="Loading your cart..." />;

  const rows = items.map((item) => ({ ...item, product: lines?.find((l) => l.id === item.id)?.product || null }));
  const problems = rows.filter((r) => !r.product || r.product.quantity < r.qty);
  const subtotal = rows.reduce((sum, r) => sum + (r.product ? r.product.price * r.qty : 0), 0);

  async function placeOrder() {
    if (!user) {
      navigate("/login", { state: { from: "/cart" } });
      return;
    }
    if (address.trim().length < 10) {
      setAddressError("Enter your full delivery address (at least 10 characters).");
      return;
    }
    setAddressError("");
    setPlacing(true);
    setOrderError(null);
    try {
      const order = await orderService.create({
        shipping_address: address.trim(),
        items: items.map((i) => ({ product_id: i.id, quantity: i.qty })),
      });
      clear();
      toast.success(`Order #${order.id} placed`);
      navigate("/orders");
    } catch (err) {
      setOrderError(err);
      reload();   // stock may have changed
    } finally {
      setPlacing(false);
    }
  }

  return (
    <div className="cart">
      <section>
        <h1>Shopping cart</h1>
        <ErrorMessage error={error} onRetry={reload} />
        {rows.map(({ id, qty, product }) => (
          <div className="cart-line card" key={id}>
            {product ? (
              <>
                <Link to={`/product/${id}`} className="cart-img"><ProductImage product={product} size="thumb" /></Link>
                <div className="cart-info">
                  <Link to={`/product/${id}`} className="pcard-name">{product.name}</Link>
                  <PriceBlock product={product} />
                  {product.quantity <= 0 ? (
                    <span className="badge badge-danger">Out of stock: remove it to continue</span>
                  ) : product.quantity < qty ? (
                    <span className="badge badge-warn">Only {product.quantity} left: reduce the quantity</span>
                  ) : null}
                </div>
                <div className="cart-actions">
                  <select value={qty} onChange={(e) => setQty(id, Number(e.target.value))} aria-label="Quantity">
                    {Array.from({ length: MAX_LINE_QTY }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{n}</option>)}
                  </select>
                  <strong>{formatCurrency(product.price * qty)}</strong>
                  <button type="button" className="link-btn" onClick={() => remove(id)}>Remove</button>
                </div>
              </>
            ) : (
              <div className="cart-info">
                <span className="muted">This product is no longer available.</span>
                <button type="button" className="link-btn" onClick={() => remove(id)}>Remove</button>
              </div>
            )}
          </div>
        ))}
      </section>

      <aside className="card summary">
        <h2>Order summary</h2>
        <div className="summary-row"><span>Subtotal ({items.reduce((n, i) => n + i.qty, 0)} items)</span><strong>{formatCurrency(subtotal)}</strong></div>
        <div className="summary-row"><span>Delivery</span><span>Included (demo)</span></div>
        <div className="summary-row total"><span>Total</span><strong>{formatCurrency(subtotal)}</strong></div>

        <FormField label="Delivery address" error={addressError}>
          <textarea rows={3} value={address} onChange={(e) => setAddress(e.target.value)} placeholder="House no, street, city, state, PIN code" />
        </FormField>
        {orderError && (
          <div className="alert alert-error" role="alert">
            <div>
              {orderError.message}
              {Array.isArray(orderError.details?.items) && (
                <ul className="bullets">{orderError.details.items.map((t) => <li key={t}>{t}</li>)}</ul>
              )}
            </div>
          </div>
        )}
        <button type="button" className="btn btn-primary btn-block btn-lg" onClick={placeOrder} disabled={placing || problems.length > 0}>
          {placing ? "Placing order..." : user ? "Place order" : "Sign in to place order"}
        </button>
        <p className="muted small">Demo store: no real payment is taken. The final total is calculated by the server.</p>
      </aside>
    </div>
  );
}