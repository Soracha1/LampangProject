"""รูปที่แนบกับรายงาน / รูปโปรไฟล์: ตรวจชนิดไฟล์จริง (magic bytes) แล้วบันทึกลงโฟลเดอร์"""
from __future__ import annotations

import base64
import re
import uuid

from app.community.errors import ApiError
from app.community.store import MAX_IMAGE_BYTES, MAX_IMAGES, UPLOAD_DIR


def image_urls(r: dict) -> list:
    return [f"/api/community/images/{n}" for n in (r.get("images") or []) if isinstance(n, str)]


# รูปที่แนบ: รับเป็น data URL (JSON) ตรวจชนิดไฟล์จาก magic bytes แล้วเก็บเป็นไฟล์ใน storage/uploads
IMAGE_TYPES = {"image/jpeg": ("jpg", (b"\xff\xd8\xff",)), "image/png": ("png", (b"\x89PNG\r\n\x1a\n",)), "image/webp": ("webp", (b"RIFF",))}
IMAGE_NAME = re.compile(r"[0-9a-f]{32}\.(jpg|png|webp)")


def decode_images(raw) -> list:
    if raw in (None, []):
        return []
    if not isinstance(raw, list) or len(raw) > MAX_IMAGES:
        raise ApiError(400, f"แนบรูปได้ไม่เกิน {MAX_IMAGES} รูป")
    out = []
    for item in raw:
        m = re.fullmatch(r"data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)", item) if isinstance(item, str) else None
        if not m:
            raise ApiError(400, "ไฟล์รูปไม่ถูกต้อง (รองรับ JPG, PNG, WebP)")
        try:
            data = base64.b64decode(m.group(2), validate=True)
        except ValueError:
            raise ApiError(400, "ไฟล์รูปเสียหาย")
        ext, magics = IMAGE_TYPES[m.group(1)]
        if len(data) > MAX_IMAGE_BYTES:
            raise ApiError(400, "รูปมีขนาดใหญ่เกินไป")
        if not any(data.startswith(x) for x in magics) or (ext == "webp" and data[8:12] != b"WEBP"):
            raise ApiError(400, "ไฟล์ที่แนบไม่ใช่รูปภาพ")
        out.append((ext, data))
    return out


def save_images(images: list) -> list:
    if not images:
        return []
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    names = []
    for ext, data in images:
        name = f"{uuid.uuid4().hex}.{ext}"
        (UPLOAD_DIR / name).write_bytes(data)
        names.append(name)
    return names


def delete_images(report: dict) -> None:
    """ลบไฟล์รูปของรายงานที่ถูกลบ (ข้ามชื่อที่ไม่ตรงรูปแบบ กันลบไฟล์อื่น)"""
    for name in report.get("images") or []:
        if isinstance(name, str) and IMAGE_NAME.fullmatch(name):
            try:
                (UPLOAD_DIR / name).unlink()
            except OSError:
                pass
