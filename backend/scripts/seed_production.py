
"""Insert 150 demo products in small, resumable batches."""

import sys
import time
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from sqlalchemy.exc import OperationalError

from app.database import SessionLocal, engine
from app.models import Inventory, Product
from app.utils.demo_catalog import build_catalog


BATCH_SIZE = 10
MAX_RETRIES = 3
RETRY_DELAY = 5


def insert_batch(batch):
    db = SessionLocal()

    try:
        names = [item["name"] for item in batch]

        existing = {
            name
            for (name,) in db.query(Product.name)
            .filter(Product.name.in_(names))
            .all()
        }

        products = []
        new_items = []

        for item in batch:
            if item["name"] in existing:
                continue

            product = Product(
                name=item["name"],
                description=item["description"],
                price=item["price"],
                category=item["category"],
                brand=item["brand"],
                subcategory=item["subcategory"],
                mrp=item["mrp"],
                rating=item["rating"],
                rating_count=item["rating_count"],
                warranty_months=item["warranty_months"],
                specs=item["specs"],
                highlights=item["highlights"],
                is_demo=True,
            )

            products.append(product)
            new_items.append(item)
            existing.add(item["name"])

        db.add_all(products)
        db.flush()

        inventory_rows = [
            Inventory(
                product_id=product.id,
                quantity=item["stock"],
                reorder_level=item["reorder_level"],
            )
            for product, item in zip(products, new_items)
        ]

        db.add_all(inventory_rows)
        db.commit()

        return len(products)

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def seed():
    catalog = build_catalog()

    print("Database host:", engine.url.host)
    print("Database name:", engine.url.database)

    confirmation = input(
        "Type SEED to initialize this database: "
    ).strip()

    if confirmation != "SEED":
        print("Seed cancelled.")
        return

    print(f"Catalog size: {len(catalog)}")
    print(f"Batch size: {BATCH_SIZE}")

    total_added = 0

    for start in range(0, len(catalog), BATCH_SIZE):
        batch = catalog[start:start + BATCH_SIZE]

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                added = insert_batch(batch)
                total_added += added

                completed = min(
                    start + BATCH_SIZE, len(catalog)
                )

                print(
                    f"Progress: {completed}/{len(catalog)} "
                    f"| Added: {added}",
                    flush=True,
                )

                break

            except OperationalError:
                engine.dispose()

                print(
                    f"Connection interrupted. "
                    f"Attempt {attempt}/{MAX_RETRIES}",
                    flush=True,
                )

                if attempt == MAX_RETRIES:
                    print(
                        "Retry limit reached. "
                        "Run the script again after checking database."
                    )
                    raise

                time.sleep(RETRY_DELAY)

        time.sleep(1)

    db = SessionLocal()

    try:
        print("\nCatalog initialization completed.")
        print("New products:", total_added)
        print("Total products:", db.query(Product).count())
        print("Total inventory:", db.query(Inventory).count())

    finally:
        db.close()


if __name__ == "__main__":
    seed()
