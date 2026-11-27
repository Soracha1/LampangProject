"""การแจ้งเตือนในระบบ (เก็บใน storage/community.json คีย์ "notifications")

- มีรายงานใหม่        → แจ้งแอดมินทุกคน
- แอดมินอนุมัติ/ไม่อนุมัติ/ลบรายงาน → แจ้งเจ้าของรายงาน
ฟังก์ชันในไฟล์นี้แก้ไข db ที่ส่งเข้ามาเท่านั้น ผู้เรียกต้องถือ db_lock และเรียก write_db เอง
"""
from __future__ import annotations

import uuid

from app.community.store import now_iso

MAX_PER_USER = 100   # เก็บการแจ้งเตือนล่าสุดต่อคนไม่เกินเท่านี้


def _place(r: dict) -> str:
    return " · ".join(x for x in (r.get("district"), r.get("tambon")) if x) or "ไม่ระบุพื้นที่"


def add(db: dict, user_id: str, kind: str, title: str, message: str, report_id: str = "") -> None:
    db["notifications"].append({"id": str(uuid.uuid4()), "userId": user_id, "type": kind, "title": title,
                                "message": message, "reportId": report_id, "read": False, "createdAt": now_iso()})
    mine = [n for n in db["notifications"] if n["userId"] == user_id]
    if len(mine) > MAX_PER_USER:
        drop = {n["id"] for n in sorted(mine, key=lambda n: n["createdAt"])[: len(mine) - MAX_PER_USER]}
        db["notifications"] = [n for n in db["notifications"] if n["id"] not in drop]


def notify_new_report(db: dict, report: dict) -> None:
    for u in db["users"]:
        if u.get("role") == "admin" and u["id"] != report["userId"]:
            add(db, u["id"], "new_report", "มีรายงานใหม่รอตรวจสอบ",
                f'{report["displayName"]} ส่ง "{report["kind"]}" · {_place(report)}', report["id"])


def notify_moderated(db: dict, report: dict, old_status: str) -> None:
    new = report.get("moderation")
    if new == old_status or new not in ("approved", "rejected") or not report.get("userId"):
        return
    if new == "approved":
        title, kind = "รายงานของคุณได้รับการอนุมัติแล้ว", "report_approved"
        msg = f'"{report["kind"]}" · {_place(report)} เผยแพร่ในหน้าชุมชนแล้ว'
    else:
        title, kind = "รายงานของคุณไม่ผ่านการตรวจสอบ", "report_rejected"
        msg = f'"{report["kind"]}" · {_place(report)}'
    if report.get("adminNote"):
        msg += f' — หมายเหตุ: {report["adminNote"]}'
    add(db, report["userId"], kind, title, msg, report["id"])


def notify_deleted_by_admin(db: dict, report: dict) -> None:
    if report.get("userId"):
        add(db, report["userId"], "report_deleted", "รายงานของคุณถูกลบโดยผู้ดูแล",
            f'"{report["kind"]}" · {_place(report)}', "")


def forget_report(db: dict, report_id: str) -> None:
    """ลบการแจ้งเตือนที่ชี้ไปยังรายงานที่ถูกลบแล้ว"""
    db["notifications"] = [n for n in db["notifications"] if n.get("reportId") != report_id]


def public(n: dict) -> dict:
    return {k: n.get(k) for k in ("id", "type", "title", "message", "reportId", "read", "createdAt")}
