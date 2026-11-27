"""
แชต: ระบบตอบสำรอง (ไม่ใช้ AI) + เครื่องมือที่ AI เรียกได้
ตัวเลขทุกตัวมาจากตารางข้อมูลและโมเดลของโปรเจกต์
"""
from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd
from fastapi import HTTPException

from app.ml import dashboard
from app.ml.model import (AMPHOE_RAIN, BEST_MIN, CAVEAT, CROP_ID, CROPS, EXCLUDE, META, NO_OK_LABEL,
                          OK_THRESHOLD, TABLE, predict_matrix, rank)
from app.routers.areas import districts


def rule_chat(payload: dict):
    """สำรอง (ไม่ใช้ AI) ตอบแชตแบบอิงโมเดล: ถ้าข้อความมีชื่ออำเภอ จะสรุปพืชแนะนำจากโมเดลของอำเภอนั้น"""
    msg = str(payload.get("message", "")).strip()
    if not msg:
        raise HTTPException(400, "message ว่าง")
    names = [a for a in AMPHOE_RAIN.index if a in msg]
    if not names:
        return {"reply": "ลองระบุชื่ออำเภอในลำปาง เช่น “อำเภอเถิน ควรปลูกอะไร” หรือใช้หน้า วิเคราะห์ดิน เพื่อใส่ค่าดินของแปลงเอง\n\n" + CAVEAT}
    a = names[0]
    df = TABLE[TABLE.amphoe == a].reset_index(drop=True)
    P = predict_matrix(df)
    w = df["area_rai"].to_numpy(); w = w / w.sum()
    r = rank((P * w[:, None]).sum(0), 3)
    lines = "\n".join(f"- {x['crop']}: {x['score']:.2f} ({x['label']})" for x in r)
    return {"reply": f"**อำเภอ{a} — พืชที่โมเดลให้คะแนนสูงสุด 3 อันดับ (เฉลี่ยถ่วงพื้นที่)**\n{lines}\n\n*{CAVEAT}*"}


# ---------- เครื่องมือให้ AI เรียก (ข้อมูลจริงจากโมเดล/ตาราง) ----------
def pick_amphoe(name: str) -> str:
    name = str(name).replace("อำเภอ", "").strip()
    for a in AMPHOE_RAIN.index:
        if a == name or name in a or a in name:
            return a
    raise ValueError(f"ไม่พบอำเภอ '{name}' มีเฉพาะ: {', '.join(AMPHOE_RAIN.index)}")


def pick_crop(name: str) -> str:
    name = str(name).strip()
    for c in CROPS:
        if c == name or name in c or c in name:
            return c
    raise ValueError(f"ไม่มีพืช '{name}' ในโมเดล มีเฉพาะ: {', '.join(CROPS)}")


def tool_district_info(amphoe: str) -> dict:
    a = pick_amphoe(amphoe)
    d = next(x for x in districts()["districts"] if x["name"] == a)
    return {k: d[k] for k in ("name", "zone", "terrain", "soil", "ph", "drain", "rain", "temp", "water", "crops")} | {"note": CAVEAT}


def weighted_scores(df: pd.DataFrame) -> np.ndarray:
    P = predict_matrix(df.reset_index(drop=True))
    w = df["area_rai"].to_numpy(float)
    w = w / w.sum() if w.sum() > 0 else np.full(len(df), 1 / len(df))
    return (P * w[:, None]).sum(0)


def tool_rank_crops(amphoe: str, tambon: Optional[str] = None) -> dict:
    a = pick_amphoe(amphoe)
    df = TABLE[TABLE.amphoe == a]
    where = f"อำเภอ{a}"
    if tambon:
        t = str(tambon).replace("ตำบล", "").strip()
        sub = df[df.tambon == t]
        if sub.empty:
            raise ValueError(f"ไม่พบตำบล '{t}' ใน{where} ตำบลที่มี: {', '.join(sorted(df.tambon.unique()))}")
        df, where = sub, f"ตำบล{t} {where}"
    ranked = rank(weighted_scores(df), 5)
    return {"area": where, "top": [{"crop": r["crop"], "score": round(r["score"], 2), "label": r["label"],
                                    "judgeable": r["crop"] not in NO_OK_LABEL} for r in ranked],
            "note": CAVEAT}


def tool_where_crop(crop: str) -> dict:
    c = pick_crop(crop)
    j = CROPS.index(c)
    rows = []
    for a in AMPHOE_RAIN.index:
        df = TABLE[TABLE.amphoe == a].reset_index(drop=True)
        P = predict_matrix(df)
        w = df["area_rai"].to_numpy(float)
        w = w / w.sum()
        rows.append({"amphoe": a, "score": round(float((P[:, j] * w).sum()), 2),
                     "areaSuitablePct": round(float(((P[:, j] >= OK_THRESHOLD) * w).sum() * 100), 1)})
    rows.sort(key=lambda r: -r["score"])
    return {"crop": c, "judgeable": c not in NO_OK_LABEL, "byAmphoe": rows, "note": CAVEAT}


def tool_province_summary() -> dict:
    f = dashboard.build(TABLE, CROPS, predict_matrix, META, EXCLUDE, NO_OK_LABEL, OK_THRESHOLD, BEST_MIN, CROP_ID)["final"]
    return {"bestCropAreaPct": [{"crop": r["crop"], "pct": r["pct"]} for r in f["bestCropArea"]],
            "suitableAreaPct": [{"crop": r["crop"], "pct": r["pct"], "judgeable": r["judgeable"]} for r in f["suitableShare"]],
            "note": f["caveat"]}


def tool_list_tambons(amphoe: str) -> dict:
    a = pick_amphoe(amphoe)
    return {"amphoe": a, "tambons": sorted(TABLE[TABLE.amphoe == a].tambon.unique().tolist())}


TOOL_IMPL = {"get_district_info": tool_district_info, "rank_crops": tool_rank_crops, "where_is_crop_suitable": tool_where_crop,
             "province_summary": tool_province_summary, "list_tambons": tool_list_tambons}
