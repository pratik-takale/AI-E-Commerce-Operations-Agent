import logging
import uuid
from pathlib import Path

from app.config import settings
from app.utils.errors import fail
from app.utils.image_types import detect_image_type

logger = logging.getLogger(__name__)
CONTENT_TYPES = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}


def upload_root() -> Path:
    root = Path(settings.UPLOAD_DIR)
    if not root.is_absolute():
        root = Path(__file__).resolve().parents[2] / root   # backend folder
    return root


def ensure_dirs() -> None:
    (upload_root() / "products").mkdir(parents=True, exist_ok=True)


def _save_s3(name: str, kind: str, data: bytes) -> str:
    required = (settings.S3_BUCKET, settings.S3_ACCESS_KEY_ID, settings.S3_SECRET_ACCESS_KEY, settings.S3_PUBLIC_BASE_URL)
    if not all(required):
        fail(503, "STORAGE_NOT_CONFIGURED", "Image storage is not configured")
    try:
        import boto3

        client = boto3.client(
            "s3",
            endpoint_url=settings.S3_ENDPOINT_URL or None,
            region_name=settings.S3_REGION,
            aws_access_key_id=settings.S3_ACCESS_KEY_ID,
            aws_secret_access_key=settings.S3_SECRET_ACCESS_KEY,
        )
        client.put_object(
            Bucket=settings.S3_BUCKET,
            Key=f"products/{name}",
            Body=data,
            ContentType=CONTENT_TYPES[kind],
            CacheControl="public, max-age=31536000, immutable",   # names are unique, so caching is safe
        )
    except Exception:
        logger.exception("Image upload to object storage failed")
        fail(503, "STORAGE_UNAVAILABLE", "The image could not be stored. Please try again.")
    return f"{settings.S3_PUBLIC_BASE_URL.rstrip('/')}/products/{name}"


def save_product_image(data: bytes) -> str:
    """Validate and store an uploaded product image. Returns its public URL or /media path."""
    if not data:
        fail(422, "EMPTY_FILE", "The file is empty")
    if len(data) > settings.MAX_IMAGE_BYTES:
        fail(413, "IMAGE_TOO_LARGE", f"Images can be at most {settings.MAX_IMAGE_BYTES // (1024 * 1024)} MB")
    kind = detect_image_type(data)
    if kind is None:
        fail(415, "UNSUPPORTED_IMAGE", "Only PNG, JPEG and WebP images are allowed")

    name = f"{uuid.uuid4().hex}.{kind}"          # the server chooses the name, never the client
    if settings.STORAGE_BACKEND == "s3":
        return _save_s3(name, kind, data)

    ensure_dirs()
    (upload_root() / "products" / name).write_bytes(data)
    return f"/media/products/{name}"