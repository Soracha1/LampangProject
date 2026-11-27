"""สมัครสมาชิก / เข้าสู่ระบบ / Google / ออกจากระบบ: /api/auth/*"""
from __future__ import annotations

import os
import re
import secrets
import time
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Body, Header, Request

from app.community.errors import ApiError
from app.community.google_auth import verify_google_token
from app.community.security import hash_token, rate_limit, public_user, authenticated, hash_password, verify_password
from app.community.store import db_lock, now_iso, read_db, write_db

router = APIRouter()


@router.post("/api/auth/register", status_code=201)
def register(request: Request, body: dict = Body(...)):
    rate_limit(request)
    name = str(body.get("name") or "").strip()
    email = str(body.get("email") or "").strip().lower()
    password = body.get("password")
    if not 2 <= len(name) <= 80:
        raise ApiError(400, "ชื่อต้องยาว 2–80 ตัวอักษร")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email) > 150:
        raise ApiError(400, "อีเมลไม่ถูกต้อง")
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        raise ApiError(400, "รหัสผ่านต้องยาว 8–128 ตัวอักษร")
    pw_hash = hash_password(password)
    with db_lock:
        db = read_db()
        if any(u["email"] == email for u in db["users"]):
            raise ApiError(409, "อีเมลนี้ถูกใช้งานแล้ว")
        user = {"id": str(uuid.uuid4()), "name": name, "email": email, "passwordHash": pw_hash, "role": "user", "createdAt": now_iso()}
        db["users"].append(user)
        write_db(db)
    return {"user": public_user(user), "message": "สมัครสมาชิกสำเร็จ กรุณาเข้าสู่ระบบ"}


@router.post("/api/auth/login")
def login(request: Request, body: dict = Body(...)):
    rate_limit(request)
    email = str(body.get("email") or "").strip().lower()
    password = body.get("password")
    with db_lock:
        db = read_db()
    user = next((u for u in db["users"] if u["email"] == email), None)
    if not user or not isinstance(password, str) or not verify_password(password, user["passwordHash"]):
        raise ApiError(401, "อีเมลหรือรหัสผ่านไม่ถูกต้อง")
    token = secrets.token_hex(32)
    expiry = int(time.time() * 1000) + 7 * 86400000
    with db_lock:
        db = read_db()
        now = time.time() * 1000
        db["sessions"] = [s for s in db["sessions"] if s["expiry"] > now]
        db["sessions"].append({"tokenHash": hash_token(token), "userId": user["id"], "expiry": expiry})
        write_db(db)
    return {"token": token, "user": public_user(user),
            "expiresAt": datetime.fromtimestamp(expiry / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")}


@router.get("/api/auth/config")
def auth_config():
    """บอก frontend ว่าเปิดปุ่ม Google ได้ไหม (มี GOOGLE_CLIENT_ID หรือไม่)"""
    return {"googleClientId": os.getenv("GOOGLE_CLIENT_ID", "").strip() or None}


@router.post("/api/auth/google")
def login_google(request: Request, body: dict = Body(...)):
    rate_limit(request)
    credential = body.get("credential")
    if not isinstance(credential, str) or not credential:
        raise ApiError(400, "ไม่พบข้อมูลบัญชี Google")
    info = verify_google_token(credential)
    email = str(info["email"]).strip().lower()
    name = (str(info.get("name") or email.split("@")[0]).strip() or "ผู้ใช้ Google")[:80]
    with db_lock:
        db = read_db()
        user = next((u for u in db["users"] if u["email"] == email), None)
        if not user:
            user = {"id": str(uuid.uuid4()), "name": name, "email": email, "passwordHash": "",
                    "role": "user", "provider": "google", "createdAt": now_iso()}
            db["users"].append(user)
        token = secrets.token_hex(32)
        expiry = int(time.time() * 1000) + 7 * 86400000
        now = time.time() * 1000
        db["sessions"] = [x for x in db["sessions"] if x["expiry"] > now]
        db["sessions"].append({"tokenHash": hash_token(token), "userId": user["id"], "expiry": expiry})
        write_db(db)
    return {"token": token, "user": public_user(user),
            "expiresAt": datetime.fromtimestamp(expiry / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")}


@router.get("/api/auth/me")
def me(authorization: Optional[str] = Header(None)):
    return {"user": authenticated(authorization)}


@router.post("/api/auth/logout")
def logout(authorization: Optional[str] = Header(None)):
    authenticated(authorization)
    th = hash_token(authorization[7:])
    with db_lock:
        db = read_db()
        db["sessions"] = [s for s in db["sessions"] if s["tokenHash"] != th]
        write_db(db)
    return {"ok": True}
