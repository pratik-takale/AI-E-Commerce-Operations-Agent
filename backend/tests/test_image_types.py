from app.utils.image_types import detect_image_type


def test_real_signatures_are_detected():
    assert detect_image_type(b"\x89PNG\r\n\x1a\n" + b"0" * 20) == "png"
    assert detect_image_type(b"\xff\xd8\xff\xe0" + b"0" * 20) == "jpg"
    assert detect_image_type(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "webp"


def test_other_content_is_rejected():
    assert detect_image_type(b"") is None
    assert detect_image_type(b"<svg xmlns='http://www.w3.org/2000/svg'></svg>") is None
    assert detect_image_type(b"%PDF-1.4") is None
    assert detect_image_type(b"RIFF\x00\x00\x00\x00WAVEfmt ") is None
    assert detect_image_type(b"GIF89a") is None