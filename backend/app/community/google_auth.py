"""ตรวจโทเคนล็อกอินด้วย Google"""
from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request

from app.community.errors import ApiError


def verify_google_token(credential: str) -> dict:
    """ตรวจ ID token กับ Google (tokeninfo) แล้วคืนข้อมูลผู้ใช้ — ต้องตั้ง GOOGLE_CLIENT_ID"""
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    if not client_id:
        raise ApiError(503, "ยังไม่ได้ตั้งค่า GOOGLE_CLIENT_ID ใน backend/.env")
    try:
        url = "https://oauth2.googleapis.com/tokeninfo?" + urllib.parse.urlencode({"id_token": credential})
        with urllib.request.urlopen(url, timeout=10) as resp:
            info = json.loads(resp.read().decode("utf-8"))
    except Exception:
        raise ApiError(401, "ตรวจสอบบัญชี Google ไม่สำเร็จ กรุณาลองใหม่")
    if info.get("aud") != client_id or info.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
        raise ApiError(401, "โทเคน Google ไม่ถูกต้อง")
    if str(info.get("email_verified")).lower() != "true" or not info.get("email"):
        raise ApiError(401, "อีเมล Google ยังไม่ได้รับการยืนยัน")
    if float(info.get("exp", 0)) < time.time():
        raise ApiError(401, "โทเคน Google หมดอายุ")
    return info
