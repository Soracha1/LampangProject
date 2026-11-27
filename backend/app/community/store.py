"""ที่เก็บข้อมูลสมาชิก/รายงาน: ไฟล์ JSON (storage/community.json) + โฟลเดอร์รูป (ตำแหน่งเดิม)"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

from app.config import BASE

STORE_FILE = Path(os.getenv("COMMUNITY_DATA_FILE", BASE / "storage" / "community.json"))
db_lock = threading.RLock()
UPLOAD_DIR = Path(os.getenv("COMMUNITY_UPLOAD_DIR", STORE_FILE.parent / "uploads"))
AVATAR_DIR = Path(os.getenv("COMMUNITY_AVATAR_DIR", STORE_FILE.parent / "avatars"))
MAX_IMAGES = 3
MAX_IMAGE_BYTES = 2 * 1024 * 1024  # ต่อรูป (หน้าเว็บย่อรูปก่อนส่งแล้ว)


# ───────────── ที่เก็บข้อมูล ─────────────
def read_db() -> dict:
    try:
        data = json.loads(STORE_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        data = {}
    return {k: (data.get(k) if isinstance(data.get(k), list) else []) for k in ("users", "sessions", "reports", "notifications")}


def write_db(db: dict) -> None:
    STORE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE_FILE.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, STORE_FILE)


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + f"{datetime.now(timezone.utc).microsecond // 1000:03d}Z"
