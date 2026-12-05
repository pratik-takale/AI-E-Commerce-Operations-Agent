"""Deterministic demo catalog of 150 electronics products.
Brands are fictional; all specs, prices and ratings are sample data."""
import random

BRANDS = ["Nova", "Zenix", "Aurora", "Vertex", "Orbit", "Pixelon", "Lumio", "Kairo"]
COLORS = ["Midnight Black", "Ocean Blue", "Titanium Grey", "Mint Green", "Pearl White", "Sunset Orange"]


def _price(value: float) -> float:
    """Retail style price ending in 99."""
    return float(int(value // 100) * 100 + 99)


def _stock(rng: random.Random) -> int:
    roll = rng.random()
    if roll < 0.04:
        return 0                      # a few out-of-stock products for demos
    if roll < 0.12:
        return rng.randint(1, 8)      # a few low-stock products
    return rng.randint(15, 120)


def _make(rng, brand, category, subcategory, name, description, price, specs, highlights, warranty):
    price = _price(price)
    return {
        "name": name,
        "brand": brand,
        "category": category,
        "subcategory": subcategory,
        "description": description,
        "price": price,
        "mrp": _price(price * rng.uniform(1.12, 1.45)),
        "specs": specs,
        "highlights": highlights,
        "warranty_months": warranty,
        "rating": round(rng.uniform(3.6, 4.7), 1),
        "rating_count": rng.randint(40, 9000),
        "stock": _stock(rng),
        "reorder_level": 10,
    }


# ---------- Smartphones: 8 brands x 5 tiers = 40 ----------
PHONE_TIERS = [
    # tier, ram, storage, price range, camera MP, battery, display, processor
    ("Lite", 4, 64, (7000, 10500), 13, 5000, "6.6-inch HD+ 90 Hz LCD", "Octa-core 2.0 GHz"),
    ("Play", 6, 128, (12000, 17000), 50, 5000, "6.7-inch FHD+ 120 Hz LCD", "Octa-core 2.4 GHz"),
    ("Neo", 8, 128, (18000, 27000), 50, 5000, "6.7-inch FHD+ 120 Hz AMOLED", "Octa-core 2.6 GHz"),
    ("Pro", 8, 256, (29000, 45000), 64, 5200, "6.78-inch 1.5K 120 Hz AMOLED", "Octa-core 3.0 GHz"),
    ("Ultra", 12, 256, (50000, 88000), 200, 5500, "6.9-inch QHD+ 144 Hz LTPO AMOLED", "Octa-core 3.3 GHz"),
]


def _phones(rng):
    out = []
    for brand in BRANDS:
        for tier, ram, storage, (lo, hi), camera, battery, display, cpu in PHONE_TIERS:
            specs = {
                "Display": display, "Processor": cpu, "RAM": f"{ram} GB", "Storage": f"{storage} GB",
                "Rear camera": f"{camera} MP", "Battery": f"{battery} mAh", "Network": "5G",
                "Operating system": "Android 14", "Colour": rng.choice(COLORS),
            }
            out.append(_make(
                rng, brand, "Smartphones", "Mobiles",
                f"{brand} {tier} 5G ({ram} GB RAM, {storage} GB) Mobile Phone",
                f"{brand} {tier} is a sample 5G smartphone with a {display} display, "
                f"{camera} MP camera and {battery} mAh battery.",
                rng.uniform(lo, hi), specs,
                [f"{ram} GB RAM and {storage} GB storage", f"{camera} MP rear camera",
                 f"{battery} mAh battery", display],
                12,
            ))
    return out


# ---------- Laptops: 5 brands x 5 configs = 25 ----------
LAPTOP_CONFIGS = [
    # label, cpu, ram, storage, screen, price range, weight, graphics
    ("Student", "Core i3", 8, "256 GB SSD", 14.0, (32000, 42000), "1.4 kg", "Integrated graphics"),
    ("Everyday", "Core i5", 16, "512 GB SSD", 15.6, (45000, 58000), "1.7 kg", "Integrated graphics"),
    ("Slim", "Core i5", 16, "512 GB SSD", 14.0, (55000, 72000), "1.2 kg", "Integrated graphics"),
    ("Creator", "Core i7", 32, "1 TB SSD", 16.0, (85000, 115000), "1.9 kg", "6 GB dedicated graphics"),
    ("Gaming", "Core i7", 16, "1 TB SSD", 15.6, (80000, 125000), "2.3 kg", "8 GB dedicated graphics"),
]


def _laptops(rng):
    out = []
    for brand in BRANDS[:5]:
        for label, cpu, ram, storage, screen, (lo, hi), weight, graphics in LAPTOP_CONFIGS:
            specs = {
                "Processor": f"Intel {cpu}-class", "RAM": f"{ram} GB", "Storage": storage,
                "Display": f"{screen:g}-inch FHD", "Graphics": graphics, "Weight": weight,
                "Operating system": "Windows 11 Home",
            }
            out.append(_make(
                rng, brand, "Laptops", "Laptops",
                f"{brand} {label} Laptop {screen:g}-inch ({cpu}, {ram} GB RAM, {storage})",
                f"{brand} {label} is a sample {screen:g}-inch laptop with {cpu}-class processor, "
                f"{ram} GB RAM and {storage}.",
                rng.uniform(lo, hi), specs,
                [f"{cpu}-class processor", f"{ram} GB RAM and {storage}", graphics, f"Weighs {weight}"],
                12,
            ))
    return out


# ---------- Tablets: 5 brands x 3 tiers = 15 ----------
TABLET_TIERS = [
    ("Lite", 4, 64, 10.1, (10000, 15500), 6000, "Wi-Fi"),
    ("Plus", 6, 128, 11.0, (18000, 30000), 8000, "Wi-Fi + 4G"),
    ("Pro", 8, 256, 12.4, (42000, 72000), 10000, "Wi-Fi + 5G"),
]


def _tablets(rng):
    out = []
    for brand in BRANDS[3:8]:
        for tier, ram, storage, screen, (lo, hi), battery, conn in TABLET_TIERS:
            specs = {
                "Display": f"{screen:g}-inch", "RAM": f"{ram} GB", "Storage": f"{storage} GB",
                "Connectivity": conn, "Battery": f"{battery} mAh", "Operating system": "Android 14",
            }
            out.append(_make(
                rng, brand, "Tablets", "Tablets",
                f"{brand} {tier} Tablet {screen:g}-inch ({ram} GB RAM, {storage} GB, {conn})",
                f"{brand} {tier} is a sample {screen:g}-inch tablet with {battery} mAh battery.",
                rng.uniform(lo, hi), specs,
                [f"{screen:g}-inch display", f"{ram} GB RAM and {storage} GB storage",
                 f"{battery} mAh battery", conn],
                12,
            ))
    return out


# ---------- Audio: 4 types x 5 brands = 20 ----------
AUDIO_TYPES = [
    ("Earbuds", "True Wireless Earbuds", (1499, 6500),
     {"Type": "In-ear, true wireless", "Battery life": "30 hours with case", "Connectivity": "Bluetooth 5.3", "Water resistance": "IPX4"}),
    ("Neckbands", "Wireless Neckband", (899, 2500),
     {"Type": "In-ear neckband", "Battery life": "40 hours", "Connectivity": "Bluetooth 5.2", "Water resistance": "IPX5"}),
    ("Headphones", "Over-Ear Wireless Headphones", (2499, 12000),
     {"Type": "Over-ear", "Battery life": "50 hours", "Connectivity": "Bluetooth 5.3", "Noise cancellation": "Active"}),
    ("Speakers", "Bluetooth Speaker", (1499, 9000),
     {"Type": "Portable speaker", "Battery life": "12 hours", "Connectivity": "Bluetooth 5.3", "Water resistance": "IPX7"}),
]
AUDIO_SERIES = ["Beat", "Bass", "Air", "Pulse", "Wave"]


def _audio(rng):
    out = []
    for t, (sub, label, (lo, hi), base) in enumerate(AUDIO_TYPES):
        for i, brand in enumerate(BRANDS[:5]):
            series = AUDIO_SERIES[(i + t) % 5]
            specs = dict(base)
            out.append(_make(
                rng, brand, "Audio", sub, f"{brand} {series} {label}",
                f"{brand} {series} is a sample {label.lower()} with {specs['Battery life']} of playback.",
                rng.uniform(lo, hi), specs,
                [f"{k}: {v}" for k, v in list(specs.items())[:4]], 12,
            ))
    return out


# ---------- Wearables: 3 types x 5 brands = 15 ----------
WEARABLE_TYPES = [
    ("Smart Watches", "Smart Watch", (2999, 9000),
     {"Display": "1.8-inch AMOLED", "Battery life": "7 days", "Features": "Calls, heart rate, SpO2", "Water resistance": "5 ATM"}),
    ("Fitness Bands", "Fitness Band", (1499, 3999),
     {"Display": "1.47-inch AMOLED", "Battery life": "14 days", "Features": "Steps, sleep, heart rate", "Water resistance": "5 ATM"}),
    ("Premium Watches", "Premium Smart Watch", (14000, 34000),
     {"Display": "1.5-inch AMOLED sapphire glass", "Battery life": "10 days", "Features": "GPS, ECG, calls", "Water resistance": "10 ATM"}),
]
WEARABLE_SERIES = ["Fit", "Active", "Sport", "Edge", "Core"]


def _wearables(rng):
    out = []
    for t, (sub, label, (lo, hi), base) in enumerate(WEARABLE_TYPES):
        for i, brand in enumerate(BRANDS[2:7]):
            series = WEARABLE_SERIES[(i + t) % 5]
            specs = dict(base)
            out.append(_make(
                rng, brand, "Wearables", sub, f"{brand} {series} {label}",
                f"{brand} {series} is a sample {label.lower()} with {specs['Battery life']} battery life.",
                rng.uniform(lo, hi), specs,
                [f"{k}: {v}" for k, v in specs.items()], 12,
            ))
    return out


# ---------- Accessories: 7 types x 5 variants = 35 ----------
# Each variant: (label, price, "Key: value; Key: value")
ACCESSORIES = [
    ("Chargers", [
        ("20W USB-C Fast Wall Charger", 799, "Output: 20 W; Ports: 1 x USB-C; Fast charging: Yes"),
        ("33W Dual Port Wall Charger", 1199, "Output: 33 W; Ports: USB-C + USB-A; Fast charging: Yes"),
        ("45W Fast Wall Charger", 1599, "Output: 45 W; Ports: 1 x USB-C; Fast charging: Yes"),
        ("65W GaN Wall Charger", 2499, "Output: 65 W; Ports: 2 x USB-C; Technology: GaN"),
        ("100W 4-Port GaN Charger", 4299, "Output: 100 W; Ports: 3 x USB-C + 1 x USB-A; Technology: GaN"),
    ]),
    ("Cables", [
        ("USB-C to USB-C Cable 1 m (60 W)", 399, "Length: 1 m; Power: 60 W; Connector: USB-C to USB-C"),
        ("USB-C to USB-C Cable 2 m (100 W)", 699, "Length: 2 m; Power: 100 W; Connector: USB-C to USB-C"),
        ("USB-C to Micro USB Cable 1 m", 299, "Length: 1 m; Power: 12 W; Connector: USB-C to Micro USB"),
        ("Braided USB-C Cable 1.5 m (60 W)", 549, "Length: 1.5 m; Power: 60 W; Material: Nylon braided"),
        ("HDMI 2.1 Cable 2 m", 899, "Length: 2 m; Resolution: up to 8K; Standard: HDMI 2.1"),
    ]),
    ("Power Banks", [
        ("10000 mAh Power Bank 22.5 W", 1299, "Capacity: 10000 mAh; Output: 22.5 W; Ports: USB-C + USB-A"),
        ("20000 mAh Power Bank 22.5 W", 1999, "Capacity: 20000 mAh; Output: 22.5 W; Ports: USB-C + 2 x USB-A"),
        ("20000 mAh Power Bank 65 W Laptop", 4499, "Capacity: 20000 mAh; Output: 65 W; Suitable for: Laptops"),
        ("30000 mAh Power Bank 45 W", 3299, "Capacity: 30000 mAh; Output: 45 W; Ports: 2 x USB-C + USB-A"),
        ("10000 mAh Magnetic Wireless Power Bank", 2799, "Capacity: 10000 mAh; Wireless output: 15 W; Mount: Magnetic"),
    ]),
    ("Mouse and Keyboards", [
        ("Wireless Mouse 2.4 GHz", 599, "Connectivity: 2.4 GHz USB receiver; DPI: 1600; Battery: 12 months"),
        ("Bluetooth Silent Mouse", 999, "Connectivity: Bluetooth 5.1; DPI: 2400; Clicks: Silent"),
        ("Wireless Keyboard Mouse Combo", 1599, "Connectivity: 2.4 GHz; Layout: Full size; Battery: 12 months"),
        ("Mechanical Keyboard", 3499, "Switches: Blue; Backlight: RGB; Connectivity: USB-C wired"),
        ("Ergonomic Vertical Mouse", 1799, "Connectivity: Bluetooth + 2.4 GHz; DPI: 4000; Design: Vertical grip"),
    ]),
    ("Bags", [
        ("Laptop Backpack 15.6-inch", 1499, "Fits: up to 15.6-inch laptop; Capacity: 25 L; Water resistant: Yes"),
        ("Anti-Theft Laptop Backpack 17-inch", 2299, "Fits: up to 17-inch laptop; Capacity: 30 L; USB charging port: Yes"),
        ("Laptop Sleeve 14-inch", 699, "Fits: up to 14-inch laptop; Material: Padded neoprene"),
        ("Laptop Messenger Bag 15.6-inch", 1799, "Fits: up to 15.6-inch laptop; Strap: Adjustable shoulder"),
        ("Travel Backpack 30 L", 2699, "Capacity: 30 L; Compartments: 3; Rain cover: Included"),
    ]),
    ("Storage", [
        ("64 GB USB 3.2 Pen Drive", 499, "Capacity: 64 GB; Interface: USB 3.2; Read speed: 100 MB/s"),
        ("128 GB USB-C Dual Pen Drive", 899, "Capacity: 128 GB; Ports: USB-C + USB-A; Read speed: 150 MB/s"),
        ("128 GB microSD Card", 899, "Capacity: 128 GB; Class: A1 U3; Read speed: 140 MB/s"),
        ("1 TB Portable SSD", 6999, "Capacity: 1 TB; Interface: USB-C 3.2; Read speed: 1000 MB/s"),
        ("2 TB Portable Hard Drive", 5499, "Capacity: 2 TB; Interface: USB 3.0; Type: HDD"),
    ]),
    ("Phone Accessories", [
        ("Tempered Glass Screen Guard (Pack of 2)", 299, "Pack: 2 pieces; Hardness: 9H; Installation: Alignment kit"),
        ("Clear Back Case", 399, "Material: Shockproof TPU; Finish: Transparent"),
        ("Adjustable Phone Stand", 499, "Material: Aluminium; Angle: Adjustable; Foldable: Yes"),
        ("Magnetic Car Phone Holder", 699, "Mount: Dashboard; Grip: Magnetic; Rotation: 360 degrees"),
        ("Ring Light with Tripod", 1299, "Size: 10-inch; Modes: 3 colour modes; Tripod height: 160 cm"),
    ]),
]
ACCESSORY_WARRANTY = {"Cables": 6, "Bags": 6, "Phone Accessories": 3}


def _accessories(rng):
    out = []
    for t, (sub, variants) in enumerate(ACCESSORIES):
        for i, (label, base_price, spec_text) in enumerate(variants):
            brand = BRANDS[(i * 3 + t) % len(BRANDS)]
            specs = dict(part.split(": ", 1) for part in spec_text.split("; "))
            out.append(_make(
                rng, brand, "Accessories", sub, f"{brand} {label}",
                f"{brand} {label}. " + ". ".join(f"{k}: {v}" for k, v in specs.items()) + ".",
                base_price * rng.uniform(0.95, 1.1), specs,
                [f"{k}: {v}" for k, v in list(specs.items())[:4]],
                ACCESSORY_WARRANTY.get(sub, 12),
            ))
    return out


def build_catalog(seed: int = 42) -> list[dict]:
    """Return exactly 150 product dicts. The same seed always gives the same catalog."""
    rng = random.Random(seed)
    return (
        _phones(rng) + _laptops(rng) + _tablets(rng)
        + _audio(rng) + _wearables(rng) + _accessories(rng)
    )