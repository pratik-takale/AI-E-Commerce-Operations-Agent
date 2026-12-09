import uuid
from pathlib import Path

from app.config import settings
from app.utils.errors import fail
from app.utils.image_types import detect_image_type


def upload_root() -> Path:
    root = Path(settings.UPLOAD_DIR)
    if not root.is_absolute():
        root = Path(__file__).resolve().parents[2] / root   # backend folder
    return root


def ensure_dirs() -> None:
    (upload_root() / "products").mkdir(parents=True, exist_ok=True)


def save_product_image(data: bytes) -> str:
    """Validate and store an uploaded product image. Returns its public path (/media/products/<name>)."""
    if not data:
        fail(422, "EMPTY_FILE", "The file is empty")
    if len(data) > settings.MAX_IMAGE_BYTES:
        fail(413, "IMAGE_TOO_LARGE", f"Images can be at most {settings.MAX_IMAGE_BYTES // (1024 * 1024)} MB")
    kind = detect_image_type(data)
    if kind is None:
        fail(415, "UNSUPPORTED_IMAGE", "Only PNG, JPEG and WebP images are allowed")

    name = f"{uuid.uuid4().hex}.{kind}"          # the server chooses the name, never the client
    ensure_dirs()
    (upload_root() / "products" / name).write_bytes(data)
    return f"/media/products/{name}"