"""Insert the 150 demo products. Safe to run again: existing names are skipped.
Run from the backend folder: python scripts/seed_catalog.py"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal
from app.models import Inventory, Product
from app.utils.demo_catalog import build_catalog


def seed() -> None:
    db = SessionLocal()
    try:
        existing = {name for (name,) in db.query(Product.name).all()}
        added = 0
        for item in build_catalog():
            if item["name"] in existing:
                continue
            product = Product(
                name=item["name"], description=item["description"], price=item["price"],
                category=item["category"], brand=item["brand"], subcategory=item["subcategory"],
                mrp=item["mrp"], rating=item["rating"], rating_count=item["rating_count"],
                warranty_months=item["warranty_months"], specs=item["specs"],
                highlights=item["highlights"], is_demo=True,
            )
            db.add(product)
            db.flush()   # get product.id
            db.add(Inventory(product_id=product.id, quantity=item["stock"],
                             reorder_level=item["reorder_level"]))
            added += 1
        db.commit()
        print(f"Added {added} demo products. Total products: {db.query(Product).count()}")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()