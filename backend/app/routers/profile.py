"""โปรไฟล์ผู้ใช้: ชื่อที่แสดง / รูปโปรไฟล์ / รหัสผ่าน (/api/auth/profile, avatar, password)"""
from __future__ import annotations

import re
import secrets
import time
import uuid
from typing import Optional

from fastapi import APIRouter, Body, Header, Request
from fastapi.responses import FileResponse

from app.community.errors import ApiError
from app.community.images import decode_images
from app.community.security import hash_token, rate_limit, public_user, authenticated, hash_password, verify_password
from app.community.store import AVATAR_DIR, db_lock, now_iso, read_db, write_db

router = APIRouter()


# ───────────── โปรไฟล์ผู้ใช้ (ชื่อที่แสดง / รูปโปรไฟล์ / รหัสผ่าน) ─────────────
# ทุก endpoint ใช้ user id จากโทเคนที่ตรวจแล้วเท่านั้น จึงแก้ได้เฉพาะบัญชีของตัวเอง · อีเมลเปลี่ยนไม่ได้
NAME_PATTERN = re.compile(r"[A-Za-z0-9\u0E00-\u0E7F .\-_]+")
MAX_AVATAR_BYTES = 2 * 1024 * 1024
AVATAR_NAME = re.compile(r"[0-9a-f]{32}\.(jpg|png|webp)")


def normalize_name(name: str) -> str:
    return re.sub(r"\s+", " ", name).strip().casefold()


def session_user(db: dict, authorization: Optional[str]) -> dict:
    """คืน dict ผู้ใช้ตัวจริงใน db (ใช้แก้ไขข้อมูล) จากโทเคนที่ผ่านการตรวจแล้ว"""
    me = authenticated(authorization)
    user = next((u for u in db["users"] if u["id"] == me["id"]), None)
    if not user:
        raise ApiError(401, "เซสชันหมดอายุ กรุณาเข้าสู่ระบบใหม่")
    return user


@router.patch("/api/auth/profile")
def update_profile(body: dict = Body(...), authorization: Optional[str] = Header(None)):
    authenticated(authorization)                     # ตรวจสิทธิ์ก่อนตรวจข้อมูลเสมอ
    name = re.sub(r"\s+", " ", str(body.get("name") or "")).strip()
    if not 2 <= len(name) <= 80:
        raise ApiError(400, "ชื่อต้องยาว 2–80 ตัวอักษร")
    if not NAME_PATTERN.fullmatch(name):
        raise ApiError(400, "ชื่อใช้ได้เฉพาะภาษาไทย ภาษาอังกฤษ ตัวเลข เว้นวรรค และ . - _")
    with db_lock:
        db = read_db()
        user = session_user(db, authorization)
        if any(u["id"] != user["id"] and normalize_name(u.get("name", "")) == normalize_name(name) for u in db["users"]):
            raise ApiError(409, "ชื่อนี้มีผู้ใช้งานแล้ว กรุณาเลือกชื่ออื่น")
        if name != user["name"]:
            user["name"] = name
            user["updatedAt"] = now_iso()
            for r in db["reports"]:              # ชื่อบนรายงานเดิมของผู้ใช้คนนี้ (ผูกด้วย userId)
                if r.get("userId") == user["id"]:
                    r["displayName"] = name
            write_db(db)
    return {"user": public_user(user), "message": "บันทึกชื่อเรียบร้อยแล้ว"}


@router.post("/api/auth/avatar")
def upload_avatar(body: dict = Body(...), authorization: Optional[str] = Header(None)):
    authenticated(authorization)
    decoded = decode_images([body.get("image")])
    ext, data = decoded[0]
    if len(data) > MAX_AVATAR_BYTES:
        raise ApiError(400, "รูปโปรไฟล์ต้องมีขนาดไม่เกิน 2 MB")
    AVATAR_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}.{ext}"
    (AVATAR_DIR / name).write_bytes(data)
    with db_lock:
        db = read_db()
        user = session_user(db, authorization)
        old = user.get("avatar")
        user["avatar"] = name
        user["updatedAt"] = now_iso()
        write_db(db)
    if old and AVATAR_NAME.fullmatch(old):
        (AVATAR_DIR / old).unlink(missing_ok=True)
    return {"user": public_user(user), "message": "เปลี่ยนรูปโปรไฟล์เรียบร้อยแล้ว"}


@router.delete("/api/auth/avatar")
def delete_avatar(authorization: Optional[str] = Header(None)):
    with db_lock:
        db = read_db()
        user = session_user(db, authorization)
        old = user.pop("avatar", None)
        user["updatedAt"] = now_iso()
        write_db(db)
    if old and AVATAR_NAME.fullmatch(old):
        (AVATAR_DIR / old).unlink(missing_ok=True)
    return {"user": public_user(user), "message": "ลบรูปโปรไฟล์แล้ว"}


@router.get("/api/auth/avatars/{name}")
def avatar_file(name: str):
    if not AVATAR_NAME.fullmatch(name) or not (AVATAR_DIR / name).is_file():
        raise ApiError(404, "ไม่พบรูป")
    media = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}[name.rsplit(".", 1)[1]]
    return FileResponse(AVATAR_DIR / name, media_type=media,
                        headers={"Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff"})


@router.post("/api/auth/password")
def change_password(request: Request, body: dict = Body(...), authorization: Optional[str] = Header(None)):
    rate_limit(request)
    authenticated(authorization)                     # ตรวจสิทธิ์ก่อนตรวจข้อมูลเสมอ
    current, new = body.get("currentPassword"), body.get("newPassword")
    if not isinstance(new, str) or not 8 <= len(new) <= 128:
        raise ApiError(400, "รหัสผ่านใหม่ต้องยาว 8–128 ตัวอักษร")
    with db_lock:
        db = read_db()
        user = session_user(db, authorization)
    if not user.get("passwordHash"):
        raise ApiError(400, "บัญชีนี้เข้าสู่ระบบด้วย Google จึงไม่มีรหัสผ่านให้เปลี่ยน")
    if not isinstance(current, str) or not verify_password(current, user["passwordHash"]):
        raise ApiError(400, "รหัสผ่านปัจจุบันไม่ถูกต้อง")
    if verify_password(new, user["passwordHash"]):
        raise ApiError(400, "รหัสผ่านใหม่ต้องไม่ซ้ำกับรหัสผ่านเดิม")
    new_hash = hash_password(new)
    token = secrets.token_hex(32)
    expiry = int(time.time() * 1000) + 7 * 86400000
    with db_lock:
        db = read_db()
        user = next(u for u in db["users"] if u["id"] == user["id"])
        user["passwordHash"] = new_hash
        user["updatedAt"] = now_iso()
        # ออกจากระบบทุกอุปกรณ์ของบัญชีนี้ แล้วออกโทเคนใหม่ให้เครื่องที่เปลี่ยนรหัส
        db["sessions"] = [s for s in db["sessions"] if s["userId"] != user["id"]]
        db["sessions"].append({"tokenHash": hash_token(token), "userId": user["id"], "expiry": expiry})
        write_db(db)
    return {"token": token, "user": public_user(user), "message": "เปลี่ยนรหัสผ่านเรียบร้อยแล้ว อุปกรณ์อื่นถูกออกจากระบบ"}
