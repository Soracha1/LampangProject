"""
ลำปาง · ปลูกดี — Backend (FastAPI) ของโมเดลแนะนำความเหมาะสมของพืช
------------------------------------------------------------------
รัน:   pip install -r requirements.txt
       uvicorn main:app --host 127.0.0.1 --port 8000 --reload
เอกสาร API อัตโนมัติ: http://127.0.0.1:8000/docs

โมเดล = HistGradientBoosting (regression 10 พืช) เรียนรู้ "คะแนนความเหมาะสม 0–1"
ที่สร้างจากกฎ FAO EcoCrop / กรมพัฒนาที่ดิน v1.0 (เป็น surrogate ของกฎ ไม่ใช่ผลผลิตจริง)
ไม่ใช้ต้นทุน/กำไร และไม่ใช้ข้อมูลว่าลำปางปลูกอะไรอยู่ตอนนี้
"""
from __future__ import annotations

import os

# 1) อ่าน backend/.env ก่อน (โมดูลอื่นอ่านค่า environment ตอนโหลด)
from app import config  # noqa: F401
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.community.bootstrap import bootstrap_admin
from app.community.seed_demo import seed_demo_reports
from app.community.errors import ApiError
from app.routers import admin, areas, auth, chat, community, dashboard, model, notifications, profile, system

app = FastAPI(title="ลำปาง · ปลูกดี — Crop Suitability API", version="1.0.0",
              description="ระบบแนะนำความเหมาะสมของพืช จ.ลำปาง จากดิน + ฝน (surrogate ของกฎ EcoCrop/LDD)")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(","),
    allow_methods=["*"], allow_headers=["*"],
)

# สมาชิก / ชุมชน / แอดมิน
for module in (auth, profile, community, admin, notifications):
    app.include_router(module.router)
bootstrap_admin()
seed_demo_reports()

# โมเดล / ข้อมูลพื้นที่ / Dashboard / แชต
for module in (system, dashboard, areas, model, chat):
    app.include_router(module.router)


# รูปแบบ error ให้เหมือน backend เดิม: {"error": "ข้อความ"} (frontend อ่านคีย์ error)
@app.exception_handler(ApiError)
async def _api_error(_: Request, exc: ApiError):
    return JSONResponse({"error": exc.message}, status_code=exc.status)


@app.exception_handler(HTTPException)
async def _http_error(_: Request, exc: HTTPException):
    return JSONResponse({"error": str(exc.detail), "detail": str(exc.detail)}, status_code=exc.status_code)


@app.exception_handler(RequestValidationError)
async def _validation_error(_: Request, exc: RequestValidationError):
    first = exc.errors()[0] if exc.errors() else {}
    where = ".".join(str(x) for x in first.get("loc", [])[1:]) or "ข้อมูล"
    msg = f"{where}: {first.get('msg', 'ข้อมูลไม่ถูกต้อง')}"
    return JSONResponse({"error": msg, "detail": msg}, status_code=422)