"""การแจ้งเตือนของผู้ใช้ที่ล็อกอินอยู่: /api/notifications"""
from __future__ import annotations

import re
from typing import Optional

from fastapi import APIRouter, Body, Header

from app.community import notifications
from app.community.errors import ApiError
from app.community.security import authenticated
from app.community.store import db_lock, read_db, write_db

router = APIRouter()
_ID = re.compile(r"[a-fA-F0-9-]{1,64}")


@router.get("/api/notifications")
def list_notifications(authorization: Optional[str] = Header(None)):
    user = authenticated(authorization)
    with db_lock:
        db = read_db()
    mine = sorted((n for n in db["notifications"] if n["userId"] == user["id"]), key=lambda n: n["createdAt"], reverse=True)
    return {"notifications": [notifications.public(n) for n in mine], "unread": sum(1 for n in mine if not n.get("read"))}


@router.post("/api/notifications/read")
def mark_read(body: dict = Body(default={}), authorization: Optional[str] = Header(None)):
    """ทำเครื่องหมายว่าอ่านแล้ว: ส่ง {"ids": [...]} เฉพาะบางรายการ หรือไม่ส่ง = ทั้งหมด"""
    user = authenticated(authorization)
    ids = body.get("ids") if isinstance(body, dict) else None
    if ids is not None and (not isinstance(ids, list) or len(ids) > 200 or not all(isinstance(i, str) and _ID.fullmatch(i) for i in ids)):
        raise ApiError(400, "รายการแจ้งเตือนไม่ถูกต้อง")
    with db_lock:
        db = read_db()
        for n in db["notifications"]:
            if n["userId"] == user["id"] and (ids is None or n["id"] in ids):
                n["read"] = True
        write_db(db)
    return {"ok": True}


@router.delete("/api/notifications/{notification_id}")
def delete_notification(notification_id: str, authorization: Optional[str] = Header(None)):
    user = authenticated(authorization)
    if not _ID.fullmatch(notification_id):
        raise ApiError(404, "ไม่พบการแจ้งเตือน")
    with db_lock:
        db = read_db()
        before = len(db["notifications"])
        db["notifications"] = [n for n in db["notifications"] if not (n["id"] == notification_id and n["userId"] == user["id"])]
        if len(db["notifications"]) == before:
            raise ApiError(404, "ไม่พบการแจ้งเตือน")
        write_db(db)
    return {"ok": True}


@router.delete("/api/notifications")
def clear_notifications(authorization: Optional[str] = Header(None)):
    user = authenticated(authorization)
    with db_lock:
        db = read_db()
        db["notifications"] = [n for n in db["notifications"] if n["userId"] != user["id"]]
        write_db(db)
    return {"ok": True}
