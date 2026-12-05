import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import ErrorMessage from "../../components/ErrorMessage";
import Pagination from "../../components/Pagination";
import Spinner from "../../components/Spinner";
import ProductCard from "../../components/store/ProductCard";
import { useFetch } from "../../hooks/useFetch";
import { productService } from "../../services/productService";

const SORTS = [
  ["relevance", "Featured"],
  ["price_asc", "Price: low to high"],
  ["price_desc", "Price: high to low"],
  ["rating", "Top rated"],
  ["discount", "Biggest discount"],
  ["newest", "Newest"],
];
const PAGE_SIZE = 12;

export default function CatalogPage() {
  const [sp, setSp] = useSearchParams();
  const get = (key) => sp.get(key) || "";
  const category = get("category");
  const brand = get("brand");
  const subcategory = get("subcategory");
  const q = get("q");
  const sort = get("sort") || "relevance";
  const page = Number(get("page")) || 1;
  const inStock = sp.get("in_stock") === "1";

  const [minPrice, setMinPrice] = useState(get("min_price"));
  const [maxPrice, setMaxPrice] = useState(get("max_price"));
  useEffect(() => {
    setMinPrice(sp.get("min_price") || "");
    setMaxPrice(sp.get("max_price") || "");
  }, [sp]);

  // The address bar is the single source of truth, so back/forward and shared links work
  function update(patch) {
    const next = new URLSearchParams(sp);
    Object.entries(patch).forEach(([key, value]) => {
      if (value === "" || value == null || value === false) next.delete(key);
      else next.set(key, String(value));
    });
    if (!("page" in patch)) next.delete("page");
    setSp(next);
  }

  const products = useFetch(
    (signal) =>
      productService.list(
        {
          category, subcategory, brand,
          q: q.length >= 2 ? q : "",
          min_price: get("min_price"),
          max_price: get("max_price"),
          min_rating: get("min_rating"),
          in_stock: inStock ? true : "",
          sort, page, page_size: PAGE_SIZE,
        },
        signal
      ),
    [sp.toString()]
  );
  const facets = useFetch((signal) => productService.facets({ category }, signal), [category]);

  const data = products.data;
  const title = q ? `Results for "${q}"` : category || "All products";

  return (
    <div className="catalog">
      <aside className="filters card" aria-label="Filters">
        <h3>Category</h3>
        <ul className="filter-list">
          <li><button type="button" className={!category ? "on" : ""} onClick={() => update({ category: "", subcategory: "", brand: "" })}>All</button></li>
          {(facets.data?.categories || []).map((c) => (
            <li key={c.name}>
              <button type="button" className={category === c.name ? "on" : ""} onClick={() => update({ category: c.name, subcategory: "", brand: "" })}>
                {c.name} <span className="muted">({c.count})</span>
              </button>
            </li>
          ))}
        </ul>

        {category && (facets.data?.subcategories || []).length > 0 && (
          <>
            <h3>Type</h3>
            <select value={subcategory} onChange={(e) => update({ subcategory: e.target.value })}>
              <option value="">All types</option>
              {facets.data.subcategories.map((s) => <option key={s.name} value={s.name}>{s.name} ({s.count})</option>)}
            </select>
          </>
        )}

        <h3>Brand</h3>
        <select value={brand} onChange={(e) => update({ brand: e.target.value })}>
          <option value="">All brands</option>
          {(facets.data?.brands || []).map((b) => <option key={b.name} value={b.name}>{b.name} ({b.count})</option>)}
        </select>

        <h3>Price (INR)</h3>
        <div className="form-row">
          <input type="number" min="0" placeholder="Min" value={minPrice} onChange={(e) => setMinPrice(e.target.value)} aria-label="Minimum price" />
          <input type="number" min="0" placeholder="Max" value={maxPrice} onChange={(e) => setMaxPrice(e.target.value)} aria-label="Maximum price" />
        </div>
        <button type="button" className="btn btn-small" onClick={() => update({ min_price: minPrice, max_price: maxPrice })}>Apply price</button>

        <h3>Rating</h3>
        <select value={get("min_rating")} onChange={(e) => update({ min_rating: e.target.value })}>
          <option value="">Any rating</option>
          <option value="4">4 stars and up</option>
          <option value="3">3 stars and up</option>
        </select>

        <label className="check">
          <input type="checkbox" checked={inStock} onChange={(e) => update({ in_stock: e.target.checked ? "1" : "" })} /> In stock only
        </label>
        <button type="button" className="btn btn-small btn-block" onClick={() => setSp(new URLSearchParams())}>Clear all filters</button>
      </aside>

      <section>
        <div className="catalog-head">
          <div>
            <h1>{title}</h1>
            {data && <span className="muted">{data.total} product{data.total === 1 ? "" : "s"}</span>}
          </div>
          <select value={sort} onChange={(e) => update({ sort: e.target.value })} aria-label="Sort by">
            {SORTS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </div>
        {q && q.length < 2 && <p className="alert alert-info">Type at least 2 letters to search.</p>}
        <ErrorMessage error={products.error} onRetry={products.reload} />
        {products.loading && !data ? (
          <Spinner label="Loading products..." />
        ) : data && data.items.length === 0 ? (
          <div className="card empty-state">
            <h3>No products found</h3>
            <p className="muted">Try removing a filter or searching for something else.</p>
          </div>
        ) : (
          <div className={products.loading ? "pgrid is-loading" : "pgrid"}>
            {(data?.items || []).map((p) => <ProductCard key={p.id} product={p} />)}
          </div>
        )}
        {data && <Pagination page={data.page} totalPages={data.total_pages} total={data.total} onChange={(p) => update({ page: p })} />}
      </section>
    </div>
  );
}