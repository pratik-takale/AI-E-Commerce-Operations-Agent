"""Index the sample documents (backend/sample_docs) into the database in use.
Run from the backend folder: python scripts/ingest_docs.py"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from fastapi import HTTPException

from app.database import SessionLocal
from app.models import User
from app.services import document_service


def main() -> None:
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.role == "admin").order_by(User.id).first()
        if admin is None:
            print("Create an admin first: python scripts/create_admin.py")
            return
        for path in sorted(Path("sample_docs").glob("*.txt")):
            source = "faq" if "faq" in path.name else "policy"
            try:
                result = document_service.ingest(db, path.name, path.read_bytes(), None, source, admin.id)
                print(f"{path.name}: {result.chunks} chunks")
            except HTTPException as exc:
                print(f"{path.name}: skipped ({exc.detail})")
    finally:
        db.close()


if __name__ == "__main__":
    main()