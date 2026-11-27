"""รายงานจากชุมชน: ประเภท/สถานะ, ตรวจข้อมูลขาเข้า, รูปแบบข้อมูลที่ส่งออก"""
from __future__ import annotations

from typing import Optional

from app.community.errors import ApiError
from app.community.images import image_urls
from app.community.security import avatar_url

TYPES = ["อัปเดตการปลูก", "ดินแห้ง", "น้ำไม่เพียงพอ", "พบโรคหรือแมลง", "เริ่มเก็บเกี่ยว", "ข้อเสนอแนะ"]
STATUSES = ["pending", "approved", "rejected"]


def public_report(r: dict, avatars: Optional[dict] = None) -> dict:
    keys = ("id", "displayName", "district", "tambon", "village", "crop", "kind", "message", "createdAt", "fieldStatus", "updatedAt")
    out = {k: r.get(k) for k in keys}
    out["isLocal"] = r.get("isLocal")          # None = รายงานเก่าที่ไม่มีข้อมูลนี้
    out["images"] = image_urls(r)
    out["authorAvatar"] = (avatars or {}).get(r.get("userId"))
    return out


def avatar_map(db: dict) -> dict:
    return {u["id"]: avatar_url(u) for u in db["users"] if u.get("avatar")}


def validate_report(b: dict) -> dict:
    def val(key: str, mx: int) -> str:
        v = b.get(key) if isinstance(b, dict) else None
        if v is not None and not isinstance(v, str):
            raise ApiError(400, f"ข้อมูล {key} ไม่ถูกต้อง")
        return (v or "").strip()[: mx + 1]
    district, tambon, village, crop, kind, message = (
        val("district", 80), val("tambon", 80), val("village", 80), val("crop", 80), val("kind", 60), val("message", 1200))
    if (not district or len(district) > 80 or len(tambon) > 80 or len(village) > 80 or len(crop) > 80
            or kind not in TYPES or len(message) < 5 or len(message) > 1200):
        raise ApiError(400, "กรุณาระบุอำเภอ ประเภทรายงาน และรายละเอียด 5–1200 ตัวอักษร")
    is_local = b.get("isLocal")
    if is_local is not None and not isinstance(is_local, bool):
        raise ApiError(400, "ข้อมูลคนในพื้นที่ไม่ถูกต้อง")
    return {"district": district, "tambon": tambon, "village": village, "crop": crop, "kind": kind, "message": message,
            "isLocal": bool(is_local)}
