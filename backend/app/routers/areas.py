"""ข้อมูลพื้นที่: GET /api/districts, GET /api/tambons, GET /api/tambons/suitability"""
from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Query

from app.ml.model import BEST_MIN, CAVEAT, CROPS, OK_THRESHOLD, RULES_VERSION, TABLE, TEXTURE, predict_matrix, rank
from app.reference import AMPHOE_CODE, DRAIN_LABEL, TEX_LABEL, WATER_SOURCES

router = APIRouter()


def weighted_quantile(values: np.ndarray, weights: np.ndarray, q: float) -> float:
    """ควอนไทล์ถ่วงน้ำหนักด้วยพื้นที่"""
    ok = ~np.isnan(values)
    v, w = values[ok], weights[ok]
    order = np.argsort(v)
    v, w = v[order], w[order]
    cum = np.cumsum(w) / w.sum()
    return float(v[min(np.searchsorted(cum, q), len(v) - 1)])


@router.get("/api/districts")
def districts():
    """ข้อมูลรายอำเภอจาก Dataset จริง (ค่าเฉลี่ยถ่วงพื้นที่) รูปแบบตรงกับที่หน้าเว็บใช้
    ไม่มีข้อมูลอุณหภูมิจริง/แหล่งน้ำใน Dataset จึงส่งค่าว่าง (หน้าเว็บจะแสดง 'ยังไม่มีข้อมูล')"""
    df = TABLE.reset_index(drop=True)
    P = predict_matrix(df)
    best = P.argmax(1)
    best_ok = P.max(1) >= BEST_MIN
    texture_names = {v: k for k, v in TEXTURE.items()}
    drain_names = {1: "ระบายน้ำแย่มาก", 2: "ระบายน้ำไม่ดี", 2.5: "ระบายน้ำค่อนข้างไม่ดี", 3: "ระบายน้ำปานกลาง", 4: "ระบายน้ำดี"}
    fert_names = {1: "ความอุดมสมบูรณ์ต่ำ", 2: "ความอุดมสมบูรณ์ปานกลาง", 3: "ความอุดมสมบูรณ์สูง"}
    out = []
    for amphoe, idx in df.groupby("amphoe").groups.items():
        idx = np.array(list(idx))
        g = df.loc[idx]
        w = g["area_rai"].to_numpy(float)
        if w.sum() <= 0:
            w = np.ones(len(g))
        mean = lambda col: float(np.nansum(g[col].to_numpy(float) * w) / w[~np.isnan(g[col].to_numpy(float))].sum())
        def dominant(col, names):
            share = g.assign(_w=w).groupby(col)["_w"].sum().sort_values(ascending=False)
            key = share.index[0]
            return names.get(key, str(key)), float(share.iloc[0] / share.sum() * 100)
        slope = mean("slope_mid")
        zone = "lowland" if slope < 7 else ("foothill" if slope < 12 else "highland")
        tex, tex_pct = dominant("tex_top_ord", texture_names)
        drain, drain_pct = dominant("drainage_ord", drain_names)
        fert, _ = dominant("fertility_ord", fert_names)
        ph = g["pH_top_mid"].to_numpy(float)
        rain = float(g["rain_annual_mean"].iloc[0])
        area_best = {}
        for j in np.unique(best[idx][best_ok[idx]]):
            m = (best[idx] == j) & best_ok[idx]
            area_best[CROPS[j]] = float(w[m].sum())
        top = sorted(area_best.items(), key=lambda kv: -kv[1])[:4]
        total = float(w.sum())
        out.append({
            "code": AMPHOE_CODE.get(amphoe, ""), "name": amphoe, "zone": zone,
            "terrain": f"ความลาดชันเฉลี่ย {slope:.1f}% · ความลึกดินเฉลี่ย {mean('depth_mid'):.0f} ซม.",
            "soil": f"เนื้อดินบนส่วนใหญ่ {tex} ({tex_pct:.0f}% ของพื้นที่) · {fert}",
            "ph": f"{mean('pH_top_mid'):.1f} (ส่วนใหญ่ {weighted_quantile(ph, w, .1):.1f}–{weighted_quantile(ph, w, .9):.1f})",
            "drain": f"{drain} ({drain_pct:.0f}% ของพื้นที่)",
            "temp": f"≈{mean('temp_rule'):.1f}°C เฉลี่ยทั้งปี (ประมาณจากข้อมูลความสูง ไม่ใช่ค่าที่วัดจริง)",
            "water": ((WATER_SOURCES[amphoe] + " · " if amphoe in WATER_SOURCES else "ยังไม่ได้ตรวจแหล่งน้ำชลประทานของอำเภอนี้ · ")
                      + f"ฝนหน้าฝน ≈{float(g['rain_wet'].iloc[0]):,.0f} มม. หน้าแล้ง ≈{float(g['rain_dry'].iloc[0]):,.0f} มม."),
            "rain": f"≈{rain:,.0f} มม./ปี · แล้ง {mean('dry_months'):.0f} เดือน",
            "crops": [c for c, _ in top],
            "tip": ("จัดอันดับจากคะแนนของโมเดลที่เรียนกฎ FAO EcoCrop/กรมพัฒนาที่ดิน (พื้นที่ที่แต่ละพืชได้คะแนนสูงสุด: "
                    + ", ".join(f"{c} {a / total * 100:.0f}%" for c, a in top)
                    + ") ไม่ใช่ผลผลิตจริง ควรตรวจสอบกับสำนักงานเกษตรอำเภอ"),
            "source": "backend/data/modeling_table.csv",
        })
    out.sort(key=lambda r: r["code"])
    return {"districts": out, "count": len(out), "source": "modeling_table.csv"}


def tambon_frame(amphoe: str, tambon: str) -> pd.DataFrame:
    sub = TABLE[(TABLE.amphoe == amphoe) & (TABLE.tambon == tambon)]
    if sub.empty:
        raise HTTPException(404, f"ไม่พบ ตำบล{tambon} อำเภอ{amphoe}")
    return sub


def nearest_label(table: dict, x: float):
    return table[min(table, key=lambda k: abs(k - x))]


@router.get("/api/tambons")
def tambons(amphoe: Optional[str] = None):
    """ตำบลทั้งหมด (รูปแบบตรงกับ frontend: id, province, district, tambon, soilType, ph, drainage, water, crops, notes ...)
    ค่าดิน = เฉลี่ยถ่วงพื้นที่ของแปลงในตำบล · crops/notes = ผลจากโมเดล (ไม่ใช่สถิติการปลูกจริง)"""
    df = (TABLE if amphoe is None else TABLE[TABLE.amphoe == amphoe]).reset_index(drop=True)
    if df.empty:
        raise HTTPException(404, "ไม่พบอำเภอนี้")
    P = predict_matrix(df)
    out = []
    for (a, t), idx in df.groupby(["amphoe", "tambon"]).groups.items():
        idx = list(idx)
        sub = df.loc[idx]
        w = sub["area_rai"].to_numpy(dtype=float)
        w = w / w.sum() if w.sum() > 0 else np.full(len(idx), 1 / len(idx))
        wavg = lambda col: float(np.nansum(sub[col].to_numpy(dtype=float) * w) / max(w[~sub[col].isna().to_numpy()].sum(), 1e-9))
        mean = (P[idx] * w[:, None]).sum(0)
        top = rank(mean, 3)
        good = [r for r in top if r["score"] >= 0.4]
        rain = wavg("rain_annual_mean")
        out.append({
            "id": f"{a}-{t}", "province": "ลำปาง", "district": a, "amphoe": a, "tambon": t,
            "soilType": nearest_label(TEX_LABEL, wavg("tex_top_ord")),
            "ph": f"{wavg('pH_top_mid'):.1f}",
            "drainage": nearest_label(DRAIN_LABEL, wavg("drainage_ord")),
            "water": f"ฝนเฉลี่ย {rain:,.0f} มม./ปี · ช่วงแล้ง {wavg('dry_months'):.0f} เดือน",
            "crops": [r["crop"] for r in top],
            "notes": ("โมเดลให้คะแนน " + " · ".join(f"{r['crop']} {r['score']:.2f}" for r in top)
                      + ("" if good else " (ไม่มีพืชใดถึง 0.4)") + " — เป็นผลคัดกรองจากกฎ EcoCrop/LDD ไม่ใช่สถิติการปลูกจริง"),
            "source": f"โมเดลเรียนกฎ {RULES_VERSION} + ข้อมูลดินกรมพัฒนาที่ดิน (ถ่วงพื้นที่แปลง {len(idx)} แปลง)",
            "updatedAt": "2026-11",
            "areaRai": round(float(sub["area_rai"].sum()), 1),
            "top3": top,
        })
    return {"tambons": sorted(out, key=lambda r: (r["district"], r["tambon"])), "caveat": CAVEAT}


@router.get("/api/tambons/suitability")
def tambon_suitability(amphoe: str = Query(...), tambon: str = Query(...)):
    """คะแนน 10 พืชของตำบล (ถ่วงน้ำหนักตามพื้นที่) + สัดส่วนพื้นที่ที่แต่ละพืชได้ ≥ 0.6"""
    sub = tambon_frame(amphoe, tambon).reset_index(drop=True)
    P = predict_matrix(sub)
    w = sub["area_rai"].to_numpy(); w = w / w.sum() if w.sum() > 0 else np.full(len(sub), 1 / len(sub))
    mean = (P * w[:, None]).sum(0)
    share_ok = ((P >= OK_THRESHOLD) * w[:, None]).sum(0)
    ranked = rank(mean)
    share = {CROPS[i]: round(float(share_ok[i]) * 100, 1) for i in range(len(CROPS))}
    for r in ranked:
        r["areaShareSuitablePct"] = share[r["crop"]] if r["suitable"] is not None else None
    return {"amphoe": amphoe, "tambon": tambon, "polygons": int(len(sub)),
            "areaRai": round(float(sub["area_rai"].sum()), 1), "recommendations": ranked, "caveat": CAVEAT}
