import base64
import binascii
import re
import uuid
from pathlib import Path
from typing import Optional

from ..config import BASE_DIR

UPLOAD_DIR = BASE_DIR / "var" / "uploads"
DATA_URL_RE = re.compile(r"^data:image/([a-zA-Z0-9.+-]+);base64,(.+)$", re.S)
ALLOWED = {"png": "png", "jpeg": "jpg", "jpg": "jpg", "gif": "gif", "webp": "webp", "bmp": "bmp"}


def save_image(data_url: str, filename: str = "") -> Optional[dict]:
    match = DATA_URL_RE.match((data_url or "").strip())
    if not match:
        return None
    ext = ALLOWED.get(match.group(1).lower())
    if ext is None:
        return None
    try:
        payload = base64.b64decode(match.group(2), validate=True)
    except (binascii.Error, ValueError):
        return None
    if not payload or len(payload) > 15 * 1024 * 1024:
        return None
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}.{ext}"
    (UPLOAD_DIR / name).write_bytes(payload)
    original = Path(filename or f"image.{ext}").name[:120]
    return {"name": name, "original_name": original}


def image_path(name: str) -> Optional[Path]:
    if not name or "/" in name or "\\" in name or name.startswith("."):
        return None
    path = UPLOAD_DIR / name
    return path if path.is_file() else None
