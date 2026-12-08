import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useCart, MAX_LINE_QTY } from "../../context/CartContext";
import { useToast } from "../../context/ToastContext";
import { productService } from "../../services/productService";
import ProductImage from "./ProductImage";

const formatPrice = (value) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(value));

export default function ChatProductCard({ item }) {
  const { add, items } = useCart();
  const toast = useToast();

  const [product, setProduct] = useState(null);
  const [loading, setLoading] = useState(true);
  const [adding, setAdding] = useState(false);
  const [added, setAdded] = useState(false);

  const busyRef = useRef(false);

  useEffect(() => {
    const controller = new AbortController();

    setLoading(true);
    setProduct(null);
    setAdded(false);

    productService
      .get(item.id, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) {
          setProduct(data);
        }
      })
      .catch(() => {
        // Keep the original recommendation visible
        // if product details cannot be loaded.
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, [item.id]);

  const display = product || item;

  const cartQty =
    items.find((entry) => entry.id === item.id)?.qty || 0;

  const quantity = product
    ? Number(product.quantity)
    : 0;

  const outOfStock = product
    ? quantity <= 0 || product.is_active === false
    : String(item.stock_status || "")
        .toLowerCase() === "out of stock";

  const limitReached = product
    ? cartQty >= Math.min(quantity, MAX_LINE_QTY)
    : false;

  async function handleAddToCart() {
    if (
      busyRef.current ||
      outOfStock ||
      limitReached ||
      !product
    ) {
      return;
    }

    busyRef.current = true;
    setAdding(true);
    setAdded(false);

    try {
      // Read the current stock before adding.
      const latest = await productService.get(item.id);

      setProduct(latest);

      if (
        latest.is_active === false ||
        Number(latest.quantity) <= 0
      ) {
        toast.error("This product is out of stock");
        return;
      }

      const allowed = Math.min(
        Number(latest.quantity),
        MAX_LINE_QTY
      );

      if (cartQty >= allowed) {
        toast.error("Maximum available quantity reached");
        return;
      }

      add(item.id, 1);
      setAdded(true);

      toast.success("Added to cart");
    } catch {
      toast.error("Unable to add product. Please try again.");
    } finally {
      busyRef.current = false;
      setAdding(false);
    }
  }

  return (
    <article className="ai-product-card">
      <div className="ai-product-main">
        <Link
          to={`/product/${item.id}`}
          className="ai-product-image"
          aria-label={display.name}
        >
          <ProductImage
            key={`${item.id}-${display.image_url || ""}`}
            product={display}
            size="thumb"
          />
        </Link>

        <div className="ai-product-info">
          <div className="ai-product-category">
            {display.brand || display.category}
          </div>

          <Link
            to={`/product/${item.id}`}
            className="ai-product-name"
          >
            {display.name}
          </Link>

          <div className="ai-product-price">
            {formatPrice(display.price)}
          </div>

          {product?.rating != null && (
            <div className="ai-product-rating">
              ★ {Number(product.rating).toFixed(1)}/5
            </div>
          )}

          <div
            className={`ai-product-stock ${
              outOfStock ? "is-out" : "is-in"
            }`}
          >
            {outOfStock
              ? "● Out of Stock"
              : loading
                ? "Checking availability..."
                : !product
                  ? item.stock_status || "Stock unverified"
                  : quantity <= 5
                    ? `● Only ${quantity} left`
                    : "● In Stock"}
          </div>
        </div>
      </div>

      <div className="ai-product-actions">
        <Link
          to={`/product/${item.id}`}
          className="ai-view-product"
        >
          View Details
        </Link>

        <button
          type="button"
          className="ai-add-product"
          disabled={
            loading ||
            adding ||
            outOfStock ||
            limitReached ||
            !product
          }
          onClick={handleAddToCart}
        >
          {outOfStock
            ? "Unavailable"
            : loading
              ? "Loading..."
              : adding
                ? "Adding..."
                : limitReached
                  ? "Limit reached"
                  : added
                    ? "✓ Added"
                    : "Add to Cart"}
        </button>
      </div>
    </article>
  );
}