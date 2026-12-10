import { Link } from "react-router-dom";
import ProductImage from "../../components/store/ProductImage";
import ProductRow from "../../components/store/ProductRow";
import { useStoreUi } from "../../context/StoreUiContext";
import "./HomePage.css";

const TILES = [
  "Smartphones",
  "Laptops",
  "Tablets",
  "Audio",
  "Wearables",
  "Accessories",
];

const AI_FEATURES = [
  {
    icon: "✦",
    title: "AI Recommendations",
    description: "Find products that match your needs.",
  },
  {
    icon: "◎",
    title: "Live Stock Check",
    description: "Check product availability with AI.",
  },
  {
    icon: "↗",
    title: "Order Tracking",
    description: "Track your orders in one conversation.",
  },
  {
    icon: "↻",
    title: "Return Assistance",
    description: "Get help with returns and refunds.",
  },
];

export default function HomePage() {
  const { openChat } = useStoreUi();

  return (
    <div className="tn-home">
      <section className="tn-hero">
        <div className="tn-hero-grid" aria-hidden="true" />

        <div className="tn-hero-content">
          <div className="tn-eyebrow">
            <span className="tn-live-dot" />
            AI-POWERED SHOPPING EXPERIENCE
          </div>

          <h1>
            Smarter Tech.
            <br />
            <span>Smarter Shopping.</span>
          </h1>

          <p>
            Discover your next favorite gadget with TechNest.
            Explore electronics, compare products, check stock
            and manage orders with your personal AI assistant.
          </p>

          <div className="tn-hero-actions">
            <Link className="tn-shop-button" to="/products">
              Explore Products <span>→</span>
            </Link>

            <button
              type="button"
              className="tn-ai-button"
              onClick={() => openChat()}
            >
              <span className="tn-sparkle">✦</span>
              Ask AI Assistant
            </button>
          </div>

          <div className="tn-hero-note">
            AI recommendations · Smart search · Order assistance
          </div>
        </div>

        <div className="tn-ai-visual" aria-hidden="true">
          <div className="tn-orb-glow" />

          <div className="tn-orbit tn-orbit-one" />
          <div className="tn-orbit tn-orbit-two" />
          <div className="tn-orbit tn-orbit-three" />

          <div className="tn-orb">
            <span>✦</span>
            <small>TechNest AI</small>
          </div>

          <div className="tn-floating-card tn-float-one">
            <span>✦</span>
            <div>
              <strong>Smart Discovery</strong>
              <small>AI recommendations</small>
            </div>
          </div>

          <div className="tn-floating-card tn-float-two">
            <span>◎</span>
            <div>
              <strong>Inventory Agent</strong>
              <small>Stock availability</small>
            </div>
          </div>

          <div className="tn-floating-card tn-float-three">
            <span>↗</span>
            <div>
              <strong>Order Agent</strong>
              <small>Order assistance</small>
            </div>
          </div>
        </div>
      </section>

      <section className="tn-features" aria-label="AI features">
        {AI_FEATURES.map((feature) => (
          <div className="tn-feature" key={feature.title}>
            <div className="tn-feature-icon">
              {feature.icon}
            </div>
            <div>
              <strong>{feature.title}</strong>
              <p>{feature.description}</p>
            </div>
          </div>
        ))}
      </section>

      <div className="tn-section-heading">
        <div>
          <span>FIND YOUR NEXT UPGRADE</span>
          <h2>Shop by Category</h2>
        </div>
        <Link to="/products">View all →</Link>
      </div>

      <section className="tiles" aria-label="Shop by category">
        {TILES.map((name) => (
          <Link
            key={name}
            to={`/products?category=${encodeURIComponent(name)}`}
            className="tile"
          >
            <ProductImage
              product={{ category: name, name, id: name }}
              size="tile"
            />
            <span>{name}</span>
          </Link>
        ))}
      </section>

      <ProductRow
        title="Top rated smartphones"
        params={{ category: "Smartphones", sort: "rating" }}
        to="/products?category=Smartphones&sort=rating"
      />

      <ProductRow
        title="Laptops for work and play"
        params={{ category: "Laptops", sort: "rating" }}
        to="/products?category=Laptops&sort=rating"
      />

      <section className="tn-ai-banner">
        <div className="tn-banner-icon">✦</div>

        <div>
          <h2>Not sure what to buy?</h2>
          <p>
            Tell our AI assistant your budget and requirements.
            Discover products that suit you.
          </p>
        </div>

        <button
          type="button"
          className="tn-shop-button"
          onClick={() => openChat()}
        >
          Let's Ask AI →
        </button>
      </section>

      <ProductRow
        title="Best deals on accessories"
        params={{ category: "Accessories", sort: "discount" }}
        to="/products?category=Accessories&sort=discount"
      />
    </div>
  );
}