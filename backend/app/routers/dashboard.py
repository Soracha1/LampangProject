"""GET /api/dashboard, GET /api/crop-stats"""
from fastapi import APIRouter

from app.ml import dashboard
from app.ml.model import BEST_MIN, CROP_ID, CROPS, EXCLUDE, META, NO_OK_LABEL, OK_THRESHOLD, TABLE, predict_matrix

router = APIRouter()


@router.get("/api/crop-stats")
def crop_stats():
    """สถิติการเพาะปลูกจริง (หน้า Dashboard) — ยังไม่มีข้อมูลจริง คืนค่าว่างเพื่อให้หน้าเว็บทำงานได้"""
    return {"stats": [], "message": "ยังไม่ได้เชื่อมข้อมูลสถิติการเพาะปลูกจริง"}


@router.get("/api/dashboard")
def dashboard_data():
    """ข้อมูลหน้า Dashboard: eda (สำรวจข้อมูล) + final (ผลจากโมเดล)"""
    return dashboard.build(TABLE, CROPS, predict_matrix, META, EXCLUDE, NO_OK_LABEL, OK_THRESHOLD, BEST_MIN, CROP_ID)
