"""Detect an image type from its first bytes. The file name and the browser's content type are not trusted."""


def detect_image_type(data: bytes) -> str | None:
    """Return 'png', 'jpg' or 'webp', or None when the bytes are not one of these images."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None