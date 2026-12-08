from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.models import Inventory, Product


def get_by_id(db: Session, product_id: int) -> Product | None:
    return (
        db.query(Product)
        .options(joinedload(Product.inventory))
        .filter(Product.id == product_id, Product.is_active.is_(True))
        .first()
    )

def list_products(
    db: Session,
    category: str | None,
    q: str | None,
    min_price: float | None,
    max_price: float | None,
    in_stock: bool,
    page: int,
    page_size: int,
    brand: str | None = None,
    subcategory: str | None = None,
    min_rating: float | None = None,
    sort: str = "relevance",
) -> tuple[list[Product], int]:
    query = db.query(Product).filter(Product.is_active.is_(True))

    if category:
        query = query.filter(func.lower(Product.category) == category.lower())
    if subcategory:
        query = query.filter(func.lower(Product.subcategory) == subcategory.lower())
    if brand:
        query = query.filter(func.lower(Product.brand) == brand.lower())
    if min_rating is not None:
        query = query.filter(Product.rating >= min_rating)
    if q:
        like = f"%{q}%"
        query = query.filter(or_(
            Product.name.ilike(like), Product.description.ilike(like),
            Product.brand.ilike(like), Product.subcategory.ilike(like),
        ))
    if min_price is not None:
        query = query.filter(Product.price >= min_price)
    if max_price is not None:
        query = query.filter(Product.price <= max_price)
    if in_stock:
        query = query.join(Inventory).filter(Inventory.quantity > 0)

    total = query.count()

    discount = ((Product.mrp - Product.price) / func.nullif(Product.mrp, 0)).desc().nulls_last()
    orderings = {
        "price_asc": (Product.price.asc(), Product.id),
        "price_desc": (Product.price.desc(), Product.id),
        "rating": (Product.rating.desc().nulls_last(), Product.rating_count.desc(), Product.id),
        "discount": (discount, Product.id),
        "newest": (Product.id.desc(),),
    }
    order = orderings.get(sort, (Product.id,))

    items = (
        query.options(joinedload(Product.inventory))
        .order_by(*order)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def facets(db: Session, category: str | None) -> dict:
    """Counts for the filter sidebar. Brands and price range follow the selected category."""
    active = Product.is_active.is_(True)
    scope = [active]
    if category:
        scope.append(func.lower(Product.category) == category.lower())

    categories = (
        db.query(Product.category, func.count(Product.id))
        .filter(active).group_by(Product.category).order_by(Product.category).all()
    )
    brands = (
        db.query(Product.brand, func.count(Product.id))
        .filter(*scope, Product.brand.isnot(None)).group_by(Product.brand).order_by(Product.brand).all()
    )
    subs = (
        db.query(Product.subcategory, func.count(Product.id))
        .filter(*scope, Product.subcategory.isnot(None)).group_by(Product.subcategory)
        .order_by(Product.subcategory).all()
    )
    low, high = db.query(func.min(Product.price), func.max(Product.price)).filter(*scope).one()
    return {"categories": categories, "brands": brands, "subcategories": subs, "low": low, "high": high}


def related(db: Session, product: Product, limit: int) -> list[Product]:
    price = float(product.price)
    return (
        db.query(Product)
        .options(joinedload(Product.inventory))
        .filter(
            Product.is_active.is_(True),
            Product.category == product.category,
            Product.id != product.id,
            Product.price.between(price * 0.5, price * 1.6),
        )
        .order_by(Product.rating.desc().nulls_last(), Product.id)
        .limit(limit)
        .all()
    )

def create(db: Session, data: dict, initial_stock: int, reorder_level: int) -> Product:
    product = Product(**data)
    db.add(product)
    db.flush()  # product.id 
    db.add(Inventory(product_id=product.id, quantity=initial_stock, reorder_level=reorder_level))
    db.commit()
    db.refresh(product)
    return product


def update(db: Session, product: Product, data: dict) -> Product:
    for field, value in data.items():
        setattr(product, field, value)
    db.commit()
    db.refresh(product)
    return product


def soft_delete(db: Session, product: Product) -> None:
    product.is_active = False
    db.commit()
def get_active_by_ids(db: Session, product_ids: list[int]) -> list[Product]:
    return (
        db.query(Product)
        .filter(Product.id.in_(product_ids), Product.is_active.is_(True))
        .all()
    )
def list_active(db: Session) -> list[Product]:
    """All active products. The catalog is small; use a search index for large catalogs."""
    return db.query(Product).filter(Product.is_active.is_(True)).order_by(Product.id).all()
def list_brands(db: Session) -> list[str]:
    rows = (
        db.query(Product.brand)
        .filter(Product.is_active.is_(True), Product.brand.isnot(None))
        .distinct().order_by(Product.brand).all()
    )
    return [row[0] for row in rows]