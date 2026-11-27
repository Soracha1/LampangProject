"""รูปแบบข้อมูลขาเข้าของ API (Pydantic)"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class PredictIn(BaseModel):
    # ดิน (ใส่เท่าที่ทราบ ที่เหลือใช้ค่ากลางของลำปาง และแจ้งใน "assumed")
    ph: Optional[float] = Field(None, ge=3, le=10, description="pH ดินบน")
    ph_low: Optional[float] = Field(None, ge=3, le=10, description="pH ดินล่าง (ไม่ใส่ = เท่ากับ ph)")
    slope_pct: Optional[float] = Field(None, ge=0, le=100, description="ความลาดชัน %")
    depth_cm: Optional[float] = Field(None, ge=0, le=300, description="ความลึกดิน ซม.")
    gravel_pct: Optional[float] = Field(None, ge=0, le=100, description="กรวด/ก้อนหิน %")
    drainage: Optional[Literal["แย่มาก", "ไม่ดี", "ค่อนข้างไม่ดี", "ปานกลาง", "ดี"]] = None
    fertility: Optional[Literal["ต่ำ", "กลาง", "สูง"]] = None
    texture: Optional[Literal["ทราย", "ร่วนปนทราย", "ร่วน", "ร่วนเหนียวปนทราย", "ร่วนเหนียว",
                              "เหนียวปนทราย", "เหนียวปนทรายแป้ง", "เหนียว"]] = Field(None, description="เนื้อดินบน")
    # ฝน: เลือกอำเภอ (ใช้ค่าฝนของอำเภอนั้น) หรือระบุเอง
    amphoe: Optional[str] = Field(None, description="ชื่ออำเภอ เช่น เถิน — ใช้ดึงค่าฝน")
    rain_annual_mm: Optional[float] = Field(None, ge=0, le=5000, description="ฝนรายปีเฉลี่ย มม. (ถ้าระบุจะใช้แทนของอำเภอ)")
    top: int = Field(10, ge=1, le=10)
