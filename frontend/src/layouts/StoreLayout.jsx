import {
  Suspense,
  useEffect,
  useRef,
  useState,
} from "react";

import {
  Link,
  Outlet,
  useLocation,
  useNavigate,
  useSearchParams,
} from "react-router-dom";

import ChatWidget from "../components/store/ChatWidget";
import Spinner from "../components/Spinner";
import { useAuth } from "../context/AuthContext";
import { useCart } from "../context/CartContext";
import { StoreUiProvider } from "../context/StoreUiContext";

const CATEGORIES = [
  "Smartphones",
  "Laptops",
  "Tablets",
  "Audio",
  "Wearables",
  "Accessories",
];

/* Navigation Icons */

function NavIcon({ name, size = 22 }) {
  const icons = {
    package: (
      <>
        <path d="m12 3 9 5-9 5-9-5 9-5Z" />
        <path d="M3 8v8l9 5 9-5V8" />
        <path d="M12 13v8M7.5 5.5l9 5" />
      </>
    ),

    cart: (
      <>
        <path d="M2 3h3l3 13h11l3-10H6" />
        <circle cx="9" cy="21" r="1" />
        <circle cx="19" cy="21" r="1" />
      </>
    ),

    user: (
      <>
        <circle cx="12" cy="8" r="4" />
        <path d="M4 21v-2a8 8 0 0 1 16 0v2" />
      </>
    ),

    logout: (
      <>
        <path d="M10 17l5-5-5-5M15 12H3" />
        <path d="M12 3h7a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-7" />
      </>
    ),

    chevron: <path d="m6 9 6 6 6-6" />,

    search: (
      <>
        <circle cx="11" cy="11" r="7" />
        <path d="m16 16 5 5" />
      </>
    ),

    admin: (
      <>
        <rect x="3" y="3" width="7" height="7" rx="1" />
        <rect x="14" y="3" width="7" height="7" rx="1" />
        <rect x="3" y="14" width="7" height="7" rx="1" />
        <rect x="14" y="14" width="7" height="7" rx="1" />
      </>
    ),
  };

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {icons[name]}
    </svg>
  );
}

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
  const location = useLocation();

  const [params] = useSearchParams();
  const [q, setQ] = useState(params.get("q") || "");

  const [accountOpen, setAccountOpen] = useState(false);
  const accountRef = useRef(null);

  const firstName =
    user?.name?.trim().split(/\s+/)[0] || "Customer";

  useEffect(() => {
    setQ(params.get("q") || "");
  }, [params]);

  useEffect(() => {
    setAccountOpen(false);
  }, [location.pathname, location.search, user?.id]);

  /* Close dropdown outside click or Escape */

  useEffect(() => {
    if (!accountOpen) return;

    function handleOutside(event) {
      if (!accountRef.current?.contains(event.target)) {
        setAccountOpen(false);
      }
    }

    function handleEscape(event) {
      if (event.key === "Escape") {
        setAccountOpen(false);
        accountRef.current
          ?.querySelector("button")
          ?.focus();
      }
    }

    document.addEventListener("pointerdown", handleOutside);
    document.addEventListener("keydown", handleEscape);

    return () => {
      document.removeEventListener("pointerdown", handleOutside);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [accountOpen]);

  function onSearch(event) {
    event.preventDefault();

    const term = q.trim();

    navigate(
      term.length >= 2
        ? `/products?q=${encodeURIComponent(term)}`
        : "/products"
    );
  }

  function handleLogout() {
    setAccountOpen(false);
    logout();
    navigate("/");
  }

  return (
    <div className="store">
      <ScrollToTop />

      <header className="store-header">
        <div className="store-bar">

          {/* Brand */}

          <Link to="/" className="store-logo tn-brand">
            TechNest<span>.</span>
          </Link>

          {/* Search */}

          <form
            className="store-search tn-search"
            onSubmit={onSearch}
            role="search"
          >
            <div className="tn-search-input">
              <NavIcon name="search" size={20} />

              <input
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Search phones, laptops, chargers..."
                aria-label="Search products"
              />
            </div>

            <button
              type="submit"
              className="btn btn-primary"
            >
              Search
            </button>
          </form>

          {/* Navigation */}

          <nav
            className="store-actions tn-nav-actions"
            aria-label="Account"
          >
            {user ? (
              <>
                {/* My Orders */}

                <Link
                  to="/orders"
                  className="tn-nav-item"
                >
                  <NavIcon name="package" size={24} />

                  <span className="tn-nav-label">
                    <small>Track your</small>
                    <strong>My Orders</strong>
                  </span>
                </Link>

                {/* Account Dropdown */}

                <div
                  className="tn-account"
                  ref={accountRef}
                >
                  <button
                    type="button"
                    className="tn-account-button"
                    onClick={() =>
                      setAccountOpen((value) => !value)
                    }
                    aria-expanded={accountOpen}
                    aria-controls="tn-account-menu"
                  >
                    <span className="tn-account-avatar">
                      {firstName.charAt(0).toUpperCase()}
                    </span>

                    <span className="tn-nav-label">
                      <small>Hello, {firstName}</small>
                      <strong>My Account</strong>
                    </span>

                    <span
                      className={`tn-chevron ${
                        accountOpen ? "is-open" : ""
                      }`}
                    >
                      <NavIcon name="chevron" size={15} />
                    </span>
                  </button>

                  {accountOpen && (
                    <div
                      className="tn-account-menu"
                      id="tn-account-menu"
                    >
                      <div className="tn-account-profile">
                        <span className="tn-account-avatar">
                          {firstName.charAt(0).toUpperCase()}
                        </span>

                        <div>
                          <strong>{user.name}</strong>
                          <small>
                            {user.role === "admin"
                              ? "Administrator"
                              : "Customer Account"}
                          </small>
                        </div>
                      </div>

                      <div className="tn-account-divider" />

                      <Link
                        to="/orders"
                        className="tn-menu-item"
                        onClick={() => setAccountOpen(false)}
                      >
                        <NavIcon name="package" size={19} />
                        My Orders
                      </Link>

                      {user.role === "admin" && (
                        <Link
                          to="/admin"
                          className="tn-menu-item"
                          onClick={() => setAccountOpen(false)}
                        >
                          <NavIcon name="admin" size={19} />
                          Admin Dashboard
                        </Link>
                      )}

                      <div className="tn-account-divider" />

                      <button
                        type="button"
                        className="tn-menu-item tn-logout"
                        onClick={handleLogout}
                      >
                        <NavIcon name="logout" size={19} />
                        Sign Out
                      </button>
                    </div>
                  )}
                </div>
              </>
            ) : (
              <Link
                to="/login"
                className="tn-nav-item"
              >
                <NavIcon name="user" />

                <span className="tn-nav-label">
                  <small>Welcome</small>
                  <strong>Sign In</strong>
                </span>
              </Link>
            )}

            {/* Shopping Cart */}

            <Link
              to="/cart"
              className="tn-nav-item tn-cart-link"
            >
              <span className="tn-cart-icon">
                <NavIcon name="cart" size={26} />

                <span className="tn-cart-count">
                  {count}
                </span>
              </span>

              <strong>Cart</strong>
            </Link>
          </nav>
        </div>

        {/* Categories */}

        <nav
          className="cat-strip"
          aria-label="Categories"
        >
          <Link to="/products">All</Link>

          {CATEGORIES.map((category) => (
            <Link
              key={category}
              to={`/products?category=${encodeURIComponent(category)}`}
            >
              {category}
            </Link>
          ))}
        </nav>
      </header>

      <main className="store-main">
        <Suspense fallback={<Spinner label="Loading..." />}>
          <Outlet />
        </Suspense>
      </main>

      <footer className="tn-footer">
  <div className="tn-footer-container">

    {/* Brand Section */}
    <div className="tn-footer-brand">
      <Link to="/" className="tn-footer-logo">
        TechNest<span>.</span>
      </Link>

      <p>
        Your intelligent destination for smarter tech
        shopping. Discover products, track orders and
        get personalized assistance powered by AI.
      </p>

      <div className="tn-footer-ai">
        <span className="tn-footer-ai-dot" />
        Powered by Agentic AI
      </div>
    </div>

    {/* Shop Section */}
    <div className="tn-footer-column">
      <h3>Explore Products</h3>

      <Link to="/products">All Products</Link>

      {CATEGORIES.map((category) => (
        <Link
          key={category}
          to={`/products?category=${encodeURIComponent(category)}`}
        >
          {category}
        </Link>
      ))}
    </div>

    {/* Customer Section */}
    <div className="tn-footer-column">
      <h3>Customer Care</h3>

      <Link to={user ? "/orders" : "/login"}>
        My Orders
      </Link>

      <Link to={user ? "/orders" : "/login"}>
        Returns & Refunds
      </Link>

      <Link to="/cart">Shopping Cart</Link>

      {!user && (
        <Link to="/login">Sign In / Register</Link>
      )}

      <span className="tn-footer-muted">
        Use Ask AI for shopping assistance.
      </span>
    </div>

    {/* Project Section */}
    <div className="tn-footer-column">
      <h3>Our Technology</h3>

      <span>Multi-Agent AI System</span>
      <span>Intelligent Product Search</span>
      <span>RAG Knowledge Retrieval</span>
      <span>Order & Inventory Management</span>

      <a
        href="https://github.com/pratik-takale"
        target="_blank"
        rel="noopener noreferrer"
      >
        Developer GitHub ↗
      </a>
    </div>
  </div>

  {/* Features */}
  <div className="tn-footer-features">
    <div className="tn-footer-feature">
      <NavIcon name="package" size={25} />

      <div>
        <strong>Order Management</strong>
        <small>Track your purchases</small>
      </div>
    </div>

    <div className="tn-footer-feature">
      <NavIcon name="search" size={25} />

      <div>
        <strong>AI-Powered Search</strong>
        <small>Discover products easily</small>
      </div>
    </div>

    <div className="tn-footer-feature">
      <NavIcon name="cart" size={25} />

      <div>
        <strong>Demo Checkout</strong>
        <small>Razorpay Test Mode</small>
      </div>
    </div>
  </div>

  {/* Copyright */}
  <div className="tn-footer-bottom">
    <p>
      © {new Date().getFullYear()} TechNest.
      AI E-Commerce Operations Agent.
    </p>

    <p className="tn-footer-disclaimer">
      Educational demo project. Product information,
      prices and ratings are sample data.
      No real payments are processed.
    </p>
  </div>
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