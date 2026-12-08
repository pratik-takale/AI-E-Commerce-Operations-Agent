"""Create embeddings for all products. Run from the backend folder:
python scripts/index_products.py          (new and changed products only)
python scripts/index_products.py --force  (everything)"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal
from app.services import product_index_service


def main() -> None:
    db = SessionLocal()
    try:
        print(product_index_service.index_products(db, force="--force" in sys.argv))
    finally:
        db.close()


if __name__ == "__main__":
    main()