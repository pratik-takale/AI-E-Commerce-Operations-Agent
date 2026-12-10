// import { useState } from "react";
import { mediaUrl } from "../../services/api";
import { useEffect, useId, useState } from "react";

const THEMES = {
  Smartphones: ["#4f46e5", "#818cf8"],
  Laptops: ["#0f766e", "#5eead4"],
  Tablets: ["#b45309", "#fbbf24"],
  Audio: ["#be185d", "#f9a8d4"],
  Wearables: ["#1d4ed8", "#93c5fd"],
  Accessories: ["#475569", "#cbd5e1"],
};
const DARK = "rgba(0,0,0,.22)";

const ICONS = {
  Smartphones: (
    <>
      <rect x="72" y="28" width="56" height="144" rx="10" />
      <rect x="78" y="42" width="44" height="108" rx="4" fill={DARK} />
      <circle cx="100" cy="161" r="4" fill={DARK} />
    </>
  ),
  Laptops: (
    <>
      <rect x="44" y="52" width="112" height="78" rx="6" />
      <rect x="50" y="58" width="100" height="66" rx="3" fill={DARK} />
      <path d="M26 138h148l-10 16H36z" />
    </>
  ),
  Tablets: (
    <>
      <rect x="46" y="34" width="108" height="132" rx="10" />
      <rect x="54" y="44" width="92" height="112" rx="4" fill={DARK} />
    </>
  ),
  Audio: (
    <>
      <path d="M52 108a48 48 0 0 1 96 0" fill="none" stroke="rgba(255,255,255,.92)" strokeWidth="9" strokeLinecap="round" />
      <rect x="42" y="104" width="24" height="44" rx="9" />
      <rect x="134" y="104" width="24" height="44" rx="9" />
    </>
  ),
  Wearables: (
    <>
      <rect x="84" y="22" width="32" height="156" rx="8" opacity=".6" />
      <circle cx="100" cy="100" r="42" />
      <circle cx="100" cy="100" r="33" fill={DARK} />
      <path d="M100 100V78M100 100l14 8" stroke="rgba(255,255,255,.92)" strokeWidth="4" strokeLinecap="round" fill="none" />
    </>
  ),
  Accessories: (
    <>
      <rect x="62" y="72" width="76" height="82" rx="12" />
      <rect x="82" y="40" width="9" height="32" rx="3" />
      <rect x="109" y="40" width="9" height="32" rx="3" />
      <rect x="93" y="154" width="14" height="26" rx="4" />
    </>
  ),
  
};
const CATEGORY_IMAGES = {
  Smartphones: "/images/products/smartphones.webp",
  Laptops: "/images/products/laptops.webp",
  Tablets: "/images/products/tablets.webp",
  Audio: "/images/products/audio.webp",
  Wearables: "/images/products/wearables.webp",
  Accessories: "/images/products/accessories.webp",
};
/** Shows product.image_url when there is one, otherwise a generated illustration. */
export default function ProductImage({
  product,
  size = "card",
}) {
  const [broken, setBroken] = useState(false);
  const [fallbackBroken, setFallbackBroken] = useState(false);
  const gradientId = useId();

  const imageUrl = product?.image_url;
  const category = product?.category || "Accessories";
  const name = product?.name || "Product";
  const fallbackImage = CATEGORY_IMAGES[category];

  useEffect(() => {
    setBroken(false);
    setFallbackBroken(false);
  }, [imageUrl, category]);

  // Priority 1: Admin uploaded image
  if (imageUrl && !broken) {
    return (
      <img
        className={`pimg pimg-${size} tn-real-image`}
        src={mediaUrl(imageUrl)}
        alt={name}
        loading="lazy"
        decoding="async"
        onError={() => setBroken(true)}
      />
    );
  }

  // Priority 2: Generic category image
  if (fallbackImage && !fallbackBroken) {
    return (
      <img
        className={`pimg pimg-${size} tn-real-image`}
        src={fallbackImage}
        alt={`Illustrative ${category} image`}
        title="Illustrative category image"
        loading="lazy"
        decoding="async"
        onError={() => setFallbackBroken(true)}
      />
    );
  }

  // Priority 3: Existing SVG fallback
  const [from, to] =
    THEMES[category] || ["#64748b", "#cbd5e1"];

  return (
    <svg
      className={`pimg pimg-${size}`}
      viewBox="0 0 200 200"
      role="img"
      aria-label={`Illustration of ${category}`}
    >
      <defs>
        <linearGradient
          id={gradientId}
          x1="0"
          y1="0"
          x2="1"
          y2="1"
        >
          <stop offset="0" stopColor={from} />
          <stop offset="1" stopColor={to} />
        </linearGradient>
      </defs>

      <rect
        width="200"
        height="200"
        fill={`url(#${gradientId})`}
      />

      <g fill="rgba(255,255,255,.92)">
        {ICONS[category] || ICONS.Accessories}
      </g>

      {product?.brand && (
        <text
          x="100"
          y="193"
          textAnchor="middle"
          fontSize="12"
          fill="#fff"
          opacity=".9"
        >
          {product.brand}
        </text>
      )}
    </svg>
  );
}