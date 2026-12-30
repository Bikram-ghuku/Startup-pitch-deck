"""
Photos the founder uploads for the slides.
"""
import hashlib
import io
import re
from pathlib import Path

from PIL import Image, ImageOps

FOLDER = Path(__file__).parent.parent / "output" / "images"
MAX_BYTES = 12 * 1024 * 1024
MAX_PIXELS = 60_000_000


def store(data: bytes) -> str:
    """Save an image as a clean JPEG and return its file name. Raises ValueError if it is not an image."""
    try:
        with Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as original:
            if original.width * original.height > MAX_PIXELS:
                raise ValueError
            image = ImageOps.exif_transpose(original).convert("RGBA")
    except Exception:
        raise ValueError("Use a JPEG, PNG or WebP photo of up to 60 megapixels") from None
    page = Image.new("RGB", image.size, "white")  # drops location and other hidden data
    page.paste(image, mask=image.getchannel("A"))
    page.thumbnail((1600, 1600))
    out = io.BytesIO()
    page.save(out, "JPEG", quality=84)
    name = hashlib.sha256(out.getvalue()).hexdigest()[:32] + ".jpg"
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / name).write_bytes(out.getvalue())
    return name


def path(name: str) -> Path | None:
    return FOLDER / name if re.fullmatch(r"[0-9a-f]{32}\.jpg", name) and (FOLDER / name).exists() else None
