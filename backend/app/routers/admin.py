"""แอดมินตรวจรายงาน: /api/admin/*"""
from __future__ import annotations

import re
from typing import Optional

from fastapi import APIRouter, Body, Header

from app.community import notifications
from app.community.errors import ApiError
from app.community.images import delete_images, image_urls
from app.community.reports import STATUSES, avatar_map, public_report
from app.community.security import require_admin
from app.community.store import db_lock, now_iso, read_db, write_db

router = APIRouter()


@router.get("/api/admin/reports")
def admin_reports(authorization: Optional[str] = Header(None)):
    require_admin(authorization)
    with db_lock:
        db = read_db()
    avatars = avatar_map(db)
    return {"reports": [{**{k: v for k, v in r.items() if k != "userId"}, "images": image_urls(r), "authorAvatar": avatars.get(r.get("userId"))}
                        for r in reversed(db["reports"])]}


@router.patch("/api/admin/reports/{report_id}")
def admin_moderate(report_id: str, body: dict = Body(...), authorization: Optional[str] = Header(None)):
    user = require_admin(authorization)
    if not re.fullmatch(r"[a-fA-F0-9-]+", report_id):
        raise ApiError(404, "ไม่พบรายงาน")
    if body.get("moderation") not in STATUSES:
        raise ApiError(400, "สถานะการตรวจสอบไม่ถูกต้อง")
    field_status = str(body.get("fieldStatus") or "").strip()
    note = str(body.get("adminNote") or "").strip()
    if len(field_status) > 160 or len(note) > 500:
        raise ApiError(400, "ข้อความสถานะหรือหมายเหตุยาวเกินไป")
    mod = body["moderation"]
    with db_lock:
        db = read_db()
        r = next((x for x in db["reports"] if x["id"] == report_id), None)
        if not r:
            raise ApiError(404, "ไม่พบรายงาน")
        old = r.get("moderation")
        r["moderation"] = mod
        r["fieldStatus"] = field_status or ("เผยแพร่แล้ว" if mod == "approved" else "ไม่ผ่านการตรวจสอบ" if mod == "rejected" else "รอตรวจสอบโดยผู้ดูแล")
        r["adminNote"] = note
        r["updatedAt"] = now_iso()
        r["moderatedBy"] = user["id"]
        notifications.notify_moderated(db, r, old)
        write_db(db)
    return {"report": public_report(r)}


@router.delete("/api/admin/reports/{report_id}")
def admin_delete(report_id: str, authorization: Optional[str] = Header(None)):
    """แอดมินลบรายงาน (ลบรูปที่แนบ และแจ้งเจ้าของรายงาน)"""
    user = require_admin(authorization)
    if not re.fullmatch(r"[a-fA-F0-9-]{1,64}", report_id):
        raise ApiError(404, "ไม่พบรายงาน")
    with db_lock:
        db = read_db()
        r = next((x for x in db["reports"] if x["id"] == report_id), None)
        if not r:
            raise ApiError(404, "ไม่พบรายงาน")
        db["reports"].remove(r)
        notifications.forget_report(db, report_id)
        if r.get("userId") != user["id"]:
            notifications.notify_deleted_by_admin(db, r)
        write_db(db)
    delete_images(r)
    return {"ok": True}
