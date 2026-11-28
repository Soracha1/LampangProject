"""รายงานตัวอย่างสำหรับสาธิตหน้า "รายงานจากคนในพื้นที่"
- เป็นข้อความสมมติ ไม่ใช่รายงานจริง id ขึ้นต้นด้วย demo- และหน้าเว็บมีข้อความแจ้งท้ายรายการเมื่อมีรายการสาธิตอยู่
- สร้างครั้งเดียวตอนเริ่มระบบ (id ขึ้นต้นด้วย demo-) ลบได้จากหน้าแอดมิน
- ปิดได้ด้วย DEMO_REPORTS=0 ใน backend/.env และไม่สร้างในโหมดใช้งานจริง (PRODUCTION / RENDER / RAILWAY_ENVIRONMENT)
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

from app.community.store import db_lock, read_db, write_db

STATUS = ""  # ไม่ใส่ป้ายซ้ำในทุกการ์ด หน้าเว็บมีข้อความแจ้งท้ายรายการแทน

# (ชื่อ, อำเภอ, ตำบล, หมู่บ้าน, พืช, ประเภท, ข้อความ, คนในพื้นที่, กี่ชั่วโมงก่อน)
SAMPLES = [
    ("ลุงสมชาย", "เกาะคา", "ลำปางหลวง", "บ้านลำปางหลวง", "ข้าวนาปี", "อัปเดตการปลูก",
     "ปักดำข้าวนาปีเสร็จแล้ว ต้นกล้าตั้งตัวดี ฝนช่วงนี้กำลังพอดี", True, 20),
    ("ป้าลำใย", "เมืองปาน", "แจ้ซ้อน", "", "ลำไย", "น้ำไม่เพียงพอ",
     "สวนลำไยแถวนี้น้ำในลำเหมืองเริ่มน้อย ถ้าฝนไม่มาอีกสัปดาห์ต้องหาน้ำเสริม", True, 52),
    ("พี่นก", "แม่ทะ", "นาครัว", "", "ข้าวโพดเลี้ยงสัตว์", "ดินแห้ง",
     "แปลงข้าวโพดดินแห้งเร็วหลังฝนหยุด ผิวดินแตกเป็นร่อง ต้องรดน้ำเพิ่ม", True, 80),
    ("น้องมะม่วง", "งาว", "บ้านอ้อน", "", "มะม่วง", "พบโรคหรือแมลง",
     "พบเพลี้ยจักจั่นที่ช่อดอกมะม่วงหลายต้น กำลังสังเกตว่าลุกลามไหม", False, 110),
    ("ลุงบุญ", "เถิน", "นาโป่ง", "", "มันสำปะหลัง", "เริ่มเก็บเกี่ยว",
     "เริ่มขุดมันสำปะหลังแปลงแรกแล้ว หัวดูสมบูรณ์ดี ราคาที่ลานรับซื้อยังไม่แน่นอน", True, 150),
    ("เกษตรกรรุ่นใหม่", "แจ้ห่ม", "บ้านสา", "", "", "ข้อเสนอแนะ",
     "อยากให้ระบบแสดงแหล่งน้ำระดับตำบลด้วย เพราะแต่ละหมู่บ้านน้ำไม่เหมือนกัน", False, 200),
]


def seed_demo_reports() -> None:
    if os.getenv("DEMO_REPORTS", "1") == "0":
        return
    if os.getenv("PRODUCTION") or os.getenv("RENDER") or os.getenv("RAILWAY_ENVIRONMENT"):
        return
    now = datetime.now(timezone.utc)
    with db_lock:
        db = read_db()
        # ลบรายการสาธิตเดิม (ของเวอร์ชันก่อน) แล้วสร้างใหม่ เพื่อให้ข้อความตรงกับเวอร์ชันนี้เสมอ
        db["reports"] = [r for r in db["reports"] if not str(r.get("id", "")).startswith("demo-")]
        for i, (name, amphoe, tambon, village, crop, kind, msg, local, hours) in enumerate(SAMPLES, 1):
            t = (now - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
            db["reports"].append({
                "id": f"demo-{i:03d}", "userId": "demo", "displayName": name, "district": amphoe, "tambon": tambon,
                "village": village, "crop": crop, "kind": kind, "message": msg, "isLocal": local, "images": [],
                "moderation": "approved", "fieldStatus": STATUS, "adminNote": "", "createdAt": t, "updatedAt": t,
            })
        write_db(db)
        print(f"เพิ่มรายงานตัวอย่าง {len(SAMPLES)} รายการ (ปิดได้ด้วย DEMO_REPORTS=0)")