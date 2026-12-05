import { formatCurrency } from "../../utils/format";

export default function PriceBlock({ product, large = false }) {
  return (
    <div className={large ? "price price-lg" : "price"}>
      <span className="price-now">{formatCurrency(product.price)}</span>
      {product.discount_percent > 0 && (
        <>
          <span className="price-mrp">{formatCurrency(product.mrp)}</span>
          <span className="price-off">{product.discount_percent}% off</span>
        </>
      )}
    </div>
  );
}