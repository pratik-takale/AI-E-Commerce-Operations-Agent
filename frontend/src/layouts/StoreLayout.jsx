import { Suspense, useEffect, useState } from "react";
import { Link, Outlet, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import ChatWidget from "../components/store/ChatWidget";
import Spinner from "../components/Spinner";
import { useAuth } from "../context/AuthContext";
import { useCart } from "../context/CartContext";
import { StoreUiProvider } from "../context/StoreUiContext";

const CATEGORIES = ["Smartphones", "Laptops", "Tablets", "Audio", "Wearables", "Accessories"];

function ScrollToTop() {
  const { pathname } = useLocation();

  useEffect(() => {
    window.scrollTo({
      top: 0,
      left: 0,
      behavior: "instant",
    });
  }, [pathname]);

  return null;
}

function StoreShell() {
  const { user, logout } = useAuth();
  const { count } = useCart();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [q, setQ] = useState(params.get("q") || "");

  // Keep the search box in sync with the address bar
  useEffect(() => setQ(params.get("q") || ""), [params]);

  function onSearch(event) {
    event.preventDefault();
    const term = q.trim();
    navigate(term.length >= 2 ? `/products?q=${encodeURIComponent(term)}` : "/products");
  }

  return (
    <div className="store">
      <ScrollToTop />
      <header className="store-header">
        <div className="store-bar">
          <Link to="/" className="store-logo">TechNest</Link>
          <form className="store-search" onSubmit={onSearch} role="search">
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search phones, laptops, chargers..." aria-label="Search products" />
            <button type="submit" className="btn btn-primary">Search</button>
          </form>
          <nav className="store-actions" aria-label="Account">
            {user ? (
              <>
                <Link to="/orders">My orders</Link>
                {user.role === "admin" && <Link to="/admin">Admin</Link>}
                <button type="button" className="link-btn" onClick={logout}>Sign out ({user.name.split(" ")[0]})</button>
              </>
            ) : (
              <Link to="/login">Sign in</Link>
            )}
            <Link to="/cart" className="cart-link">Cart <span className="cart-count">{count}</span></Link>
          </nav>
        </div>
        <nav className="cat-strip" aria-label="Categories">
          <Link to="/products">All</Link>
          {CATEGORIES.map((c) => (
            <Link key={c} to={`/products?category=${c}`}>{c}</Link>
          ))}
        </nav>
      </header>

      <main className="store-main">
        <Suspense fallback={<Spinner label="Loading..." />}>
          <Outlet />
        </Suspense>
      </main>

      <footer className="store-footer">
        TechNest is a demo store built for a learning project. Brands, products, prices and ratings are sample data,
        and no real payments are processed.
      </footer>
      <ChatWidget />
    </div>
  );
}

export default function StoreLayout() {
  return (
    <StoreUiProvider>
      <StoreShell />
    </StoreUiProvider>
  );
}