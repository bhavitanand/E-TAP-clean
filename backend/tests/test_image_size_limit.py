"""A small file that declares a huge picture must not reach the decoders (it would exhaust the server's memory)."""
import base64
import io
import struct
import zlib

import pytest
from PIL import Image

from forensics import image_forensics
from forensics.attachment_forensics import analyze_attachments
from forensics.image_forensics import scan_image_attachment
from forensics.qr_trace import build_qr_trace


def png_header_only(width, height):
    """A valid PNG header declaring width x height with no picture data behind it (about 60 bytes)."""
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IEND", b"")


def real_png(width=40, height=30):
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), "white").save(buffer, "PNG")
    return buffer.getvalue()


@pytest.fixture(autouse=True)
def decoders_must_not_run(monkeypatch):
    """Fail loudly if an oversized image is ever handed to OpenCV or Tesseract."""
    def boom(*args, **kwargs):
        raise AssertionError("an oversized image reached a decoder")
    monkeypatch.setattr(image_forensics, "_decode_qr_pyzbar", boom, raising=False)
    monkeypatch.setattr(image_forensics, "_decode_qr_opencv", boom, raising=False)


@pytest.mark.parametrize("width,height", [(30000, 30000), (60000, 60000), (100000, 1000)])
def test_a_huge_declared_size_is_not_decoded(width, height):
    data = png_header_only(width, height)
    assert len(data) < 100
    result = scan_image_attachment(data, "tiny.png")
    assert result["qr_status"] == "image_too_large"
    assert result["qr_urls"] == [] and result["ocr_text"] == ""


def test_the_limit_can_be_changed(monkeypatch):
    monkeypatch.setattr(image_forensics, "MAX_IMAGE_PIXELS", 1000)
    assert scan_image_attachment(real_png(40, 30), "a.png")["qr_status"] == "image_too_large"   # 1200 px
    assert image_forensics._declared_pixels(real_png(10, 10)) == 100


def test_a_normal_image_is_still_scanned(monkeypatch):
    monkeypatch.undo()
    result = scan_image_attachment(real_png(), "ok.png")
    assert result["qr_status"] in {"no_qr_found", "decoder_unavailable"}


def test_unreadable_headers_are_not_passed_to_the_decoders():
    assert scan_image_attachment(b"\x89PNG\r\n\x1a\n" + b"junk" * 10, "bad.png")["qr_status"] == "image_unreadable"
    assert scan_image_attachment(b"not an image at all", "x.png")["qr_status"] == "image_unreadable"


def test_the_report_says_the_image_was_not_checked_and_never_calls_it_safe():
    attachment = {"filename": "tiny.png", "content_type": "image/png",
                  "content_bytes_b64": base64.b64encode(png_header_only(30000, 30000)).decode()}
    analysed = analyze_attachments([attachment])
    image = analysed["attachments"][0]
    assert image["is_image"] and image["qr_status"] == "image_too_large"
    entry = build_qr_trace(analysed["attachments"])["entries"][0]
    assert entry["checked"] is False
