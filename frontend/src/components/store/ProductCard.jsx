import { Link } from "react-router-dom";
import { useCart } from "../../context/CartContext";
import { useToast } from "../../context/ToastContext";
import PriceBlock from "./PriceBlock";
import ProductImage from "./ProductImage";
import Rating from "./Rating";

export default function ProductCard({ product }) {
  const { add } = useCart();
  const toast = useToast();
  const out = product.quantity <= 0;
  const link = `/product/${product.id}`;

  return (
    <article className="pcard">
      <Link to={link} className="pcard-media" aria-label={product.name}>
        <ProductImage product={product} />
        {!product.image_url && (
  <span className="tn-image-note">
    Illustrative image
  </span>
)}
        {product.discount_percent >= 20 && <span className="pcard-tag">{product.discount_percent}% off</span>}
      </Link>
      <div className="pcard-body">
        {product.brand && <div className="pcard-brand">{product.brand}</div>}
        <Link to={link} className="pcard-name">{product.name}</Link>
        <Rating value={product.rating} count={product.rating_count} />
        <PriceBlock product={product} />
        <div className="pcard-foot">
          {out ? (
            <span className="badge badge-danger">Out of stock</span>
          ) : product.quantity <= 5 ? (
            <span className="badge badge-warn">Only {product.quantity} left</span>
          ) : (
            <span className="badge badge-ok">In stock</span>
          )}
          <button
            type="button"
            className="btn btn-primary btn-small"
            disabled={out}
            onClick={() => { add(product.id, 1); toast.success("Added to cart"); }}
          >
            Add to cart
          </button>
        </div>
      </div>
    </article>
  );
}