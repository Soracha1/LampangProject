"""รหัสผ่าน (PBKDF2), โทเคนเข้าสู่ระบบ, ตรวจสิทธิ์, กันยิงคำขอถี่"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time
from typing import Optional

from fastapi import Request

from app.community.errors import ApiError
from app.community.store import db_lock, read_db


# ───────────── รหัสผ่าน / โทเคน ─────────────
PBKDF2_ROUNDS = 600_000


def hash_password(password: str) -> str:
    """PBKDF2-HMAC-SHA256 (มีในทุกเครื่อง — Python ของ macOS บางรุ่นไม่มี hashlib.scrypt)"""
    salt = secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), PBKDF2_ROUNDS, dklen=64)
    return f"pbkdf2_sha256${PBKDF2_ROUNDS}${salt}${derived.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    if not encoded:
        return False
    try:
        if encoded.startswith("pbkdf2_sha256$"):
            _, rounds, salt, hexed = encoded.split("$", 3)
            stored = bytes.fromhex(hexed)
            check = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(rounds), dklen=len(stored))
            return hmac.compare_digest(check, stored)
        if ":" in encoded and hasattr(hashlib, "scrypt"):      # รหัสเก่าจาก backend Node (scrypt)
            salt, hexed = encoded.split(":", 1)
            stored = bytes.fromhex(hexed)
            check = hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1, dklen=len(stored))
            return hmac.compare_digest(check, stored)
    except Exception:
        return False
    return False


def hash_token(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()


def avatar_url(u: Optional[dict]) -> Optional[str]:
    name = (u or {}).get("avatar")
    return f"/api/auth/avatars/{name}" if isinstance(name, str) and name else None


def public_user(u: dict) -> dict:
    # hasPassword = False สำหรับบัญชีที่สมัครผ่าน Google (ยังไม่มีรหัสผ่านให้เปลี่ยน)
    return {"id": u["id"], "name": u["name"], "email": u["email"], "role": u["role"],
            "avatar": avatar_url(u), "hasPassword": bool(u.get("passwordHash"))}


def authenticated(authorization: Optional[str]) -> dict:
    if not authorization or not re.fullmatch(r"Bearer [a-fA-F0-9]{64}", authorization):
        raise ApiError(401, "กรุณาเข้าสู่ระบบ")
    th = hash_token(authorization[7:])
    with db_lock:
        db = read_db()
    now = time.time() * 1000
    session = next((s for s in db["sessions"] if s["tokenHash"] == th and s["expiry"] > now), None)
    user = session and next((u for u in db["users"] if u["id"] == session["userId"]), None)
    if not user:
        raise ApiError(401, "เซสชันหมดอายุ กรุณาเข้าสู่ระบบใหม่")
    return public_user(user)


def require_admin(authorization: Optional[str]) -> dict:
    user = authenticated(authorization)
    if user["role"] != "admin":
        raise ApiError(403, "เฉพาะผู้ดูแลระบบ")
    return user


# ───────────── กันยิงถี่ ─────────────
_hits: dict = {}


def rate_limit(request: Request) -> None:
    key = request.client.host if request.client else "?"
    now = time.time()
    first, count = _hits.get(key, (now, 0))
    if now - first > 600:
        first, count = now, 0
    count += 1
    _hits[key] = (first, count)
    if count > 30:
        raise ApiError(429, "ส่งคำขอถี่เกินไป กรุณาลองใหม่ภายหลัง")
