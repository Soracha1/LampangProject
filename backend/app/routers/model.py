"""GET /api/model/info, GET /api/model/options, POST /api/predict"""
from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, HTTPException

from app.ml.model import (AMPHOE_RAIN, BEST_MIN, BUNDLE, CAVEAT, CROP_ID, DRAINAGE, FEATURES, FERTILITY,
                          NO_OK_LABEL, OK_THRESHOLD, TEXTURE, CROPS, predict_matrix, rank)
from app.schemas import PredictIn

router = APIRouter()


@router.get("/api/model/info")
def model_info():
    return {
        "type": "surrogate", "algorithm": "HistGradientBoosting (regression, 10 พืช)",
        "rulesVersion": BUNDLE["rules_version"], "okThreshold": OK_THRESHOLD,
        "features": FEATURES, "inputRanges": BUNDLE["ranges"],
        "crops": [{"name": c, "id": CROP_ID.get(c, c), "canJudgeSuitable": c not in NO_OK_LABEL} for c in CROPS],
        "evaluation": {"MAE_LOAO": 0.003, "baselineMAE": 0.234, "top3Overlap": 0.96,
                       "top3OverlapNonDuplicate": 0.85, "top3OverlapRuleJitter20pct": 0.64,
                       "note": "วัดเทียบกฎ ไม่ใช่ผลผลิตจริง 94% ของแปลงทดสอบมีฝาแฝดในชุดฝึก"},
        "caveat": CAVEAT,
    }


@router.get("/api/model/options")
def options():
    """ตัวเลือกสำหรับฟอร์ม frontend"""
    return {"drainage": list(DRAINAGE), "fertility": list(FERTILITY), "texture": list(TEXTURE),
            "amphoe": sorted(AMPHOE_RAIN.index.tolist())}


@router.post("/api/predict")
def predict(body: PredictIn):
    row = {c: BUNDLE["medians"][c] for c in FEATURES}
    used: dict[str, float] = {}

    provided = set()
    def put(name, value, key):
        if value is not None:
            row[name] = float(value); provided.add(name); used[key] = float(value)

    put("pH_top_mid", body.ph, "ph")
    put("pH_low_mid", body.ph_low if body.ph_low is not None else body.ph, "ph_low")
    put("slope_mid", body.slope_pct, "slope_pct")
    put("depth_mid", body.depth_cm, "depth_cm")
    put("Gravel_mid", body.gravel_pct, "gravel_pct")
    if body.gravel_pct is not None and "top_gravelly" in row:
        row["top_gravelly"] = float(body.gravel_pct >= 35); provided.add("top_gravelly")
    put("drainage_ord", DRAINAGE.get(body.drainage) if body.drainage else None, "drainage")
    put("fertility_ord", FERTILITY.get(body.fertility) if body.fertility else None, "fertility")
    if body.texture:
        put("tex_top_ord", TEXTURE[body.texture], "texture")

    if body.amphoe:
        if body.amphoe not in AMPHOE_RAIN.index:
            raise HTTPException(404, f"ไม่รู้จักอำเภอ '{body.amphoe}' (ดู /api/model/options)")
        for k, v in AMPHOE_RAIN.loc[body.amphoe].items():
            if k in row:
                row[k] = float(v); provided.add(k)
    if body.rain_annual_mm is not None:
        ratio = body.rain_annual_mm / max(row.get("rain_annual_mean", 1), 1)
        for k in ("rain_annual_mean", "rain_wet", "rain_dry"):
            if k in row: row[k] = row[k] * ratio
        row["rain_annual_mean"] = float(body.rain_annual_mm); provided.update(["rain_annual_mean", "rain_wet", "rain_dry"])

    X = pd.DataFrame([row])
    scores = predict_matrix(X)[0]
    ranked = rank(scores, body.top)
    best = ranked[0]
    assumed_feats = [c for c in FEATURES if c not in provided]
    n_in = len(provided)
    return {
        "recommendations": ranked,
        "bestCrop": best["crop"] if best["score"] >= BEST_MIN else None,
        "message": (f"พืชที่เหมาะที่สุดคือ {best['crop']} (คะแนน {best['score']:.2f})"
                    if best["score"] >= BEST_MIN else "ไม่มีพืชใดในรายการที่เหมาะกับแปลงนี้ (คะแนนสูงสุดต่ำกว่า 0.4)"),
        "inputsUsed": used,
        "assumedFeatures": assumed_feats,
        "confidenceNote": ("ใส่ข้อมูลน้อย ผลอิงค่ากลางของลำปางเป็นส่วนใหญ่" if n_in < 6 else
                           "ใส่ข้อมูลค่อนข้างครบ"),
        "caveat": CAVEAT,
    }
