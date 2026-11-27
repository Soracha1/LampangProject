"""รายงานชุมชน: /api/community/*"""
from __future__ import annotations

import re
import uuid
from typing import Optional

from fastapi import APIRouter, Body, Header
from fastapi.responses import FileResponse

from app.community import notifications
from app.community.errors import ApiError
from app.community.images import IMAGE_NAME, decode_images, delete_images, save_images
from app.community.reports import avatar_map, public_report, validate_report
from app.community.security import authenticated
from app.community.store import UPLOAD_DIR, db_lock, now_iso, read_db, write_db

router = APIRouter()


@router.get("/api/community/posts")
def public_posts():
    with db_lock:
        db = read_db()
    posts = sorted((r for r in db["reports"] if r.get("moderation") == "approved"), key=lambda r: r["createdAt"], reverse=True)
    avatars = avatar_map(db)
    return {"posts": [public_report(r, avatars) for r in posts]}


@router.get("/api/community/mine")
def my_posts(authorization: Optional[str] = Header(None)):
    user = authenticated(authorization)
    with db_lock:
        db = read_db()
    mine = sorted((r for r in db["reports"] if r.get("userId") == user["id"]), key=lambda r: r["createdAt"], reverse=True)
    avatars = avatar_map(db)
    return {"posts": [{**public_report(r, avatars), "moderation": r.get("moderation"), "adminNote": r.get("adminNote", "")} for r in mine]}


@router.post("/api/community/posts", status_code=201)
def create_post(body: dict = Body(...), authorization: Optional[str] = Header(None)):
    user = authenticated(authorization)
    fields = validate_report(body)
    images = decode_images(body.get("images"))
    fields["images"] = save_images(images)
    now = now_iso()
    report = {"id": str(uuid.uuid4()), "userId": user["id"], "displayName": user["name"], **fields,
              "moderation": "pending", "fieldStatus": "รอตรวจสอบโดยผู้ดูแล", "adminNote": "", "createdAt": now, "updatedAt": now}
    with db_lock:
        db = read_db()
        db["reports"].append(report)
        notifications.notify_new_report(db, report)
        write_db(db)
    return {"post": {**public_report(report), "moderation": "pending"}, "message": "ส่งให้ผู้ดูแลตรวจสอบแล้ว"}


@router.delete("/api/community/posts/{report_id}")
def delete_my_post(report_id: str, authorization: Optional[str] = Header(None)):
    """เจ้าของลบรายงานของตัวเองได้ทุกสถานะ (ลบรูปที่แนบและการแจ้งเตือนที่เกี่ยวข้องด้วย)"""
    user = authenticated(authorization)
    if not re.fullmatch(r"[a-fA-F0-9-]{1,64}", report_id):
        raise ApiError(404, "ไม่พบรายงาน")
    with db_lock:
        db = read_db()
        r = next((x for x in db["reports"] if x["id"] == report_id and x.get("userId") == user["id"]), None)
        if not r:
            raise ApiError(404, "ไม่พบรายงาน")
        db["reports"].remove(r)
        notifications.forget_report(db, report_id)
        write_db(db)
    delete_images(r)
    return {"ok": True}


@router.get("/api/community/images/{name}")
def report_image(name: str):
    """รูปที่แนบกับรายงาน (ชื่อไฟล์สุ่ม เดาไม่ได้ · ตรวจรูปแบบชื่อเพื่อกัน path traversal)"""
    if not IMAGE_NAME.fullmatch(name):
        raise ApiError(404, "ไม่พบรูป")
    path = UPLOAD_DIR / name
    if not path.is_file():
        raise ApiError(404, "ไม่พบรูป")
    media = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}[name.rsplit(".", 1)[1]]
    return FileResponse(path, media_type=media, headers={"Cache-Control": "public, max-age=604800", "X-Content-Type-Options": "nosniff"})
