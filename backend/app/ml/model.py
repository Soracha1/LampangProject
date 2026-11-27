"""
โมเดลแนะนำความเหมาะสมของพืช (HistGradientBoosting, 10 พืช)
เรียนรู้ "คะแนนความเหมาะสม 0–1" จากกฎ FAO EcoCrop / กรมพัฒนาที่ดิน v1.0 (surrogate ของกฎ ไม่ใช่ผลผลิตจริง)
โหลดตารางข้อมูลและโมเดลครั้งเดียวตอนเริ่มระบบ
"""
from __future__ import annotations

import os
import warnings
from pathlib import Path
from typing import Optional

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.multioutput import MultiOutputRegressor

from app.config import BASE

DATA = Path(os.getenv("MODEL_DATA", BASE / "data" / "modeling_table.csv"))
MODEL_FILE = Path(os.getenv("MODEL_FILE", BASE / "model.joblib"))
OK_THRESHOLD = 0.6      # คะแนน ≥ 0.6 = "เหมาะ"
BEST_MIN = 0.4          # ต่ำกว่า 0.4 = ไม่แนะนำพืชใดเลย
RULES_VERSION = "v1.0-237d1c2ddf0f"
SEED = 42

META = ["amphoe", "tambon", "group", "area_rai", "split", "rules_version", "best_crop", "best_score"]
EXCLUDE = ["elev_m", "temp_rule"]            # ใช้สร้างเฉลยในกฎ แต่ไม่ใช่ feature ของโมเดล

# ชื่อไทย -> id ที่ frontend ใช้ใน src/data/cropGuide.js / cropLookup.js
CROP_ID = {
    "มันสำปะหลัง": "cassava", "ข้าวโพดเลี้ยงสัตว์": "maize", "ลำไย": "longan",
    "สับปะรด": "pineapple", "กระเทียม": "garlic", "ถั่วเหลือง": "soybean",
    "มะม่วง": "mango", "ข้าวนาปี": "rice", "อ้อยโรงงาน": "sugarcane",
    "กาแฟอาราบิกา": "arabica",
}
# พืชที่ไม่มีแปลงไหนถึง 0.6 ในลำปาง (ฝนน้อยกว่าที่พืชต้องการ) -> คะแนนเรียงอันดับได้ แต่ไม่ควรตัดสิน เหมาะ/ไม่เหมาะ
NO_OK_LABEL = {"ลำไย", "อ้อยโรงงาน", "กาแฟอาราบิกา"}

DRAINAGE = {"แย่มาก": 1, "ไม่ดี": 2, "ค่อนข้างไม่ดี": 2.5, "ปานกลาง": 3, "ดี": 4}
FERTILITY = {"ต่ำ": 1, "กลาง": 2, "สูง": 3}
TEXTURE = {"ทราย": 1, "ร่วนปนทราย": 2, "ร่วน": 3, "ร่วนเหนียวปนทราย": 3.5, "ร่วนเหนียว": 4,
           "เหนียวปนทราย": 4.5, "เหนียวปนทรายแป้ง": 5, "เหนียว": 5}


# ───────────────────────── โหลด / ฝึกโมเดล ─────────────────────────
def load_table() -> pd.DataFrame:
    if not DATA.exists():
        raise RuntimeError(f"ไม่พบไฟล์ข้อมูล {DATA}")
    return pd.read_csv(DATA, encoding="utf-8-sig")


def train(df: pd.DataFrame) -> dict:
    suit = [c for c in df.columns if c.startswith("suit_")]
    ok = [c for c in df.columns if c.startswith("ok_")]
    feats = [c for c in df.columns if c not in META + suit + ok + EXCLUDE]
    feats = [c for c in feats if df[c].nunique() > 1]
    model = MultiOutputRegressor(
        HistGradientBoostingRegressor(max_iter=200, learning_rate=0.08, random_state=SEED))
    model.fit(df[feats], df[suit].values)       # ฝึกด้วยข้อมูลทั้งหมด (train+val+test) เพื่อใช้งานจริง
    bundle = {"model": model, "features": feats, "crops": [c[5:] for c in suit],
              "sklearn": sklearn.__version__, "medians": df[feats].median().to_dict(), "rules_version": RULES_VERSION,
              "ranges": {c: [float(df[c].min()), float(df[c].max())] for c in feats}}
    joblib.dump(bundle, MODEL_FILE)
    return bundle


def get_bundle() -> dict:
    # ใช้ไฟล์โมเดลที่เซฟไว้ก็ต่อเมื่อ sklearn เวอร์ชันตรงกับเครื่องนี้ ไม่งั้นฝึกใหม่ (~6 วินาที)
    if MODEL_FILE.exists():
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error")
                b = joblib.load(MODEL_FILE)
            if b.get("sklearn") == sklearn.__version__:
                return b
        except Exception:
            pass
    return train(load_table())


TABLE = load_table()
BUNDLE = get_bundle()
FEATURES: list[str] = BUNDLE["features"]
CROPS: list[str] = BUNDLE["crops"]


def predict_matrix(X: pd.DataFrame) -> np.ndarray:
    return np.clip(BUNDLE["model"].predict(X[FEATURES]), 0, 1)


def label_for(score: float) -> str:
    return "เหมาะ" if score >= OK_THRESHOLD else ("พอใช้ / ก้ำกึ่ง" if score >= 0.3 else "ไม่เหมาะ")


def rank(scores: np.ndarray, top: Optional[int] = None) -> list[dict]:
    order = np.argsort(-scores)
    out = []
    for i in order[: top or len(order)]:
        c, s = CROPS[i], float(scores[i])
        out.append({
            "crop": c, "id": CROP_ID.get(c, c), "score": round(s, 3),
            "label": label_for(s),
            "suitable": (s >= OK_THRESHOLD) if c not in NO_OK_LABEL else None,
            "note": "ฝนลำปางน้อยกว่าที่พืชนี้ต้องการ ใช้ดูอันดับได้ แต่ไม่ควรตัดสิน เหมาะ/ไม่เหมาะ จากคะแนนนี้"
                    if c in NO_OK_LABEL else None,
        })
    return out


CAVEAT = ("ผลนี้มาจากโมเดลที่เรียนรู้กฎ FAO EcoCrop/กรมพัฒนาที่ดิน ไม่ใช่ผลผลิตจริง "
          "ไม่คิดต้นทุน/กำไร และไม่ได้ตรวจกับผู้เชี่ยวชาญ ใช้คัดกรองเบื้องต้นก่อนตัดสินใจปลูก")


# ค่าฝนของแต่ละอำเภอ (ใช้ในฟอร์มทำนาย / แชต)
AMPHOE_RAIN = (TABLE.groupby("amphoe")[["rain_annual_mean", "rain_annual_std", "rain_wet", "rain_dry", "dry_months"]]
               .first())
