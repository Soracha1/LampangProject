"""
ตั้งค่ากลาง: ตำแหน่งโฟลเดอร์ และการอ่านไฟล์ backend/.env
ต้อง import โมดูลนี้ก่อนโมดูลอื่น เพราะหลายโมดูลอ่านค่า environment ตอนโหลด
"""
from __future__ import annotations

import os
from pathlib import Path

# โฟลเดอร์ backend/ (ตำแหน่งเดิมของ data/, storage/, model.joblib, .env)
BASE = Path(__file__).resolve().parent.parent


def _load_env(path: Path) -> None:
    """อ่านค่าจากไฟล์ .env (บรรทัด KEY=VALUE) โดยไม่ต้องติดตั้งแพ็กเกจเพิ่ม · ค่าที่ตั้งใน environment มีสิทธิ์เหนือกว่า"""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env(BASE / ".env")
