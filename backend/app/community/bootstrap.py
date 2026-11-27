"""สร้างบัญชีแอดมินคนแรกตอนเริ่มระบบ"""
from __future__ import annotations

import os
import uuid

from app.community.security import hash_password
from app.community.store import db_lock, now_iso, read_db, write_db


# ───────────── แอดมินคนแรก (จาก ADMIN_EMAIL / ADMIN_PASSWORD) ─────────────
DEFAULT_ADMIN_ID = "superadmin"
DEFAULT_ADMIN_PASSWORD = "admin"


def bootstrap_admin() -> None:
    """สร้างแอดมินคนแรก: ใช้ ADMIN_EMAIL/ADMIN_PASSWORD จาก .env ถ้าตั้งไว้ (รหัสอย่างน้อย 12 ตัว)
    ถ้าไม่ได้ตั้ง จะใช้บัญชีเริ่มต้นสำหรับทดลองในเครื่อง  id: superadmin / password: admin"""
    email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("ADMIN_PASSWORD", "")
    using_default = not email and not password
    if using_default and (os.getenv("PRODUCTION") or os.getenv("RENDER") or os.getenv("RAILWAY_ENVIRONMENT")):
        print("⚠️  โหมดใช้งานจริง: ไม่สร้างแอดมินเริ่มต้น กรุณาตั้ง ADMIN_EMAIL / ADMIN_PASSWORD (อย่างน้อย 12 ตัว)")
        return
    if using_default:
        email, password = DEFAULT_ADMIN_ID, DEFAULT_ADMIN_PASSWORD
    elif not email or not password or len(password) < 12:
        raise RuntimeError("ตั้งค่า ADMIN_EMAIL และ ADMIN_PASSWORD (อย่างน้อย 12 ตัวอักษร) ให้ครบ")
    with db_lock:
        db = read_db()
        exist = next((u for u in db["users"] if u["email"] == email), None)
        if exist:
            if exist["role"] != "admin":
                raise RuntimeError("ADMIN_EMAIL ชนกับบัญชีผู้ใช้ทั่วไป กรุณาเลือกอีเมลอื่น")
        else:
            db["users"].append({"id": str(uuid.uuid4()), "name": "ผู้ดูแลระบบ", "email": email,
                                "passwordHash": hash_password(password), "role": "admin", "createdAt": now_iso()})
            write_db(db)
            print("สร้างบัญชีแอดมินครั้งแรกเรียบร้อยแล้ว")
    if using_default:
        print("⚠️  กำลังใช้แอดมินเริ่มต้น (superadmin / admin) เหมาะกับทดลองในเครื่องเท่านั้น "
              "ก่อนเปิดให้คนอื่นใช้ ให้ตั้ง ADMIN_EMAIL / ADMIN_PASSWORD ใน backend/.env แล้วลบบัญชีนี้ใน storage/community.json")
