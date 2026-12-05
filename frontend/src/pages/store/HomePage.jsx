import { Link } from "react-router-dom";
import ProductImage from "../../components/store/ProductImage";
import ProductRow from "../../components/store/ProductRow";
import { useStoreUi } from "../../context/StoreUiContext";

const TILES = ["Smartphones", "Laptops", "Tablets", "Audio", "Wearables", "Accessories"];

export default function HomePage() {
  const { openChat } = useStoreUi();
  return (
    <>
      <section className="hero">
        <div>
          <h1>Electronics, made easy</h1>
          <p>Phones, laptops, tablets, audio, wearables and accessories. Ask the AI assistant to find products, check stock and track your orders.</p>
          <div className="hero-actions">
            <Link className="btn btn-primary" to="/products">Shop now</Link>
            <button type="button" className="btn" onClick={() => openChat()}>Ask the AI assistant</button>
          </div>
        </div>
      </section>

      <section className="tiles" aria-label="Shop by category">
        {TILES.map((name) => (
          <Link key={name} to={`/products?category=${name}`} className="tile">
            <ProductImage product={{ category: name, name, id: name }} size="tile" />
            <span>{name}</span>
          </Link>
        ))}
      </section>

      <ProductRow title="Top rated smartphones" params={{ category: "Smartphones", sort: "rating" }} to="/products?category=Smartphones&sort=rating" />
      <ProductRow title="Laptops for work and play" params={{ category: "Laptops", sort: "rating" }} to="/products?category=Laptops&sort=rating" />
      <ProductRow title="Best deals on accessories" params={{ category: "Accessories", sort: "discount" }} to="/products?category=Accessories&sort=discount" />
    </>
  );
}