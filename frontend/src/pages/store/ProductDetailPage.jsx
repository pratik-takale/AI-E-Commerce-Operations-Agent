import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import ErrorMessage from "../../components/ErrorMessage";
import Spinner from "../../components/Spinner";
import PriceBlock from "../../components/store/PriceBlock";
import ProductCard from "../../components/store/ProductCard";
import ProductImage from "../../components/store/ProductImage";
import Rating from "../../components/store/Rating";
import { MAX_LINE_QTY, useCart } from "../../context/CartContext";
import { useStoreUi } from "../../context/StoreUiContext";
import { useToast } from "../../context/ToastContext";
import { useFetch } from "../../hooks/useFetch";
import { productService } from "../../services/productService";
import { formatCurrency } from "../../utils/format";

export default function ProductDetailPage() {
  const { id } = useParams();
  const productId = Number(id);
  const navigate = useNavigate();
  const toast = useToast();
  const { add } = useCart();
  const { openChat } = useStoreUi();
  const [qty, setQty] = useState(1);

  const { data: product, loading, error, reload } = useFetch((signal) => productService.get(productId, signal), [productId]);
  const related = useFetch((signal) => productService.related(productId, signal), [productId]);

  useEffect(() => setQty(1), [productId]);

  if (loading && !product) return <Spinner label="Loading product..." />;
  if (error && !product) {
    return (
      <div>
        <ErrorMessage error={error} onRetry={error.status === 404 ? undefined : reload} />
        <Link to="/products">Back to all products</Link>
      </div>
    );
  }

  const out = product.quantity <= 0;
  const maxQty = Math.max(1, Math.min(product.quantity, MAX_LINE_QTY));
  const specs = Object.entries(product.specs || {});

  // Questions that open the AI assistant with the exact product name
  const askAi = [
    `Is ${product.name} in stock?`,
    `Show me ${product.category.toLowerCase()} under ${Math.ceil((product.price * 1.2) / 1000) * 1000}`,
    "What is your return policy?",
    `Order 1 ${product.name}`,
  ];

  function addToCart(goToCart) {
    add(product.id, qty);
    if (goToCart) navigate("/cart");
    else toast.success("Added to cart");
  }

  return (
    <>
      <nav className="breadcrumb" aria-label="Breadcrumb">
        <Link to="/">Home</Link> / <Link to={`/products?category=${product.category}`}>{product.category}</Link> / <span>{product.name}</span>
      </nav>

      <div className="detail">
        <div className="detail-media card"><ProductImage product={product} size="detail" /></div>

        <div className="detail-info">
          {product.brand && <div className="pcard-brand">{product.brand}</div>}
          <h1>{product.name}</h1>
          <Rating value={product.rating} count={product.rating_count} />
          <PriceBlock product={product} large />
          <p className="muted small">Inclusive of all taxes (demo price)</p>
          {product.price >= 3000 && (
            <p className="emi">EMI from {formatCurrency(Math.ceil(product.price / 12))} per month for 12 months (illustrative, demo store)</p>
          )}

          <p className={out ? "stock stock-out" : product.quantity <= 5 ? "stock stock-low" : "stock stock-ok"}>
            {out ? "Currently out of stock" : product.quantity <= 5 ? `Only ${product.quantity} left in stock` : "In stock"}
          </p>

          {!out && (
            <div className="qty-row">
              <label htmlFor="qty">Quantity</label>
              <select id="qty" value={qty} onChange={(e) => setQty(Number(e.target.value))}>
                {Array.from({ length: maxQty }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{n}</option>)}
              </select>
            </div>
          )}

          <div className="buy-row">
            <button type="button" className="btn btn-lg" disabled={out} onClick={() => addToCart(false)}>Add to cart</button>
            <button type="button" className="btn btn-primary btn-lg" disabled={out} onClick={() => addToCart(true)}>Buy now</button>
          </div>

          <ul className="trust">
            <li>7-day return on delivered items (see return policy)</li>
            {product.warranty_months ? <li>Manufacturer warranty: {product.warranty_months} months</li> : null}
            <li>Delivery in 3 to 7 business days</li>
          </ul>

          {product.highlights.length > 0 && (
            <>
              <h3>Highlights</h3>
              <ul className="bullets">{product.highlights.map((h) => <li key={h}>{h}</li>)}</ul>
            </>
          )}

          <div className="ask-ai card">
            <strong>Ask our AI assistant about this product</strong>
            <div className="chips">
              {askAi.map((text) => (
                <button type="button" key={text} className="chip" onClick={() => openChat(text)}>{text}</button>
              ))}
            </div>
          </div>
        </div>
      </div>

      {specs.length > 0 && (
        <section className="card section">
          <h2>Specifications</h2>
          <table className="table specs">
            <tbody>{specs.map(([key, value]) => <tr key={key}><th scope="row">{key}</th><td>{value}</td></tr>)}</tbody>
          </table>
        </section>
      )}

      <section className="card section">
        <h2>About this product</h2>
        <p>{product.description}</p>
        {product.is_demo && <p className="muted small">Demo product: sample data, not a real retailer listing.</p>}
      </section>

      {related.data && related.data.length > 0 && (
        <section className="row-section">
          <div className="row-head"><h2>Related products</h2></div>
          <div className="pgrid">{related.data.map((p) => <ProductCard key={p.id} product={p} />)}</div>
        </section>
      )}
    </>
  );
}