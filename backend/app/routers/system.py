"""GET /api/health"""
from fastapi import APIRouter

from app.ml.model import BUNDLE, CROPS, FEATURES, TABLE

router = APIRouter()


@router.get("/api/health")
def health():
    return {"status": "ok", "service": "lampang-plookdee-model", "modelLoaded": True,
            "rulesVersion": BUNDLE["rules_version"], "crops": len(CROPS), "features": len(FEATURES),
            "trainingRows": int(len(TABLE))}
