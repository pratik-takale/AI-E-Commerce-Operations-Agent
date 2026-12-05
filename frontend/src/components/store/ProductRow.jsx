import { Link } from "react-router-dom";
import ErrorMessage from "../ErrorMessage";
import Spinner from "../Spinner";
import { useFetch } from "../../hooks/useFetch";
import { productService } from "../../services/productService";
import ProductCard from "./ProductCard";

export default function ProductRow({ title, params, to }) {
  const { data, loading, error, reload } = useFetch(
    (signal) => productService.list({ ...params, page: 1, page_size: 8 }, signal),
    [JSON.stringify(params)]
  );
  return (
    <section className="row-section">
      <div className="row-head">
        <h2>{title}</h2>
        {to && <Link to={to}>See all</Link>}
      </div>
      {loading && !data ? (
        <Spinner />
      ) : error ? (
        <ErrorMessage error={error} onRetry={reload} />
      ) : (
        <div className="pgrid">{data.items.map((p) => <ProductCard key={p.id} product={p} />)}</div>
      )}
    </section>
  );
}