"""POST /api/chat"""
from fastapi import APIRouter, HTTPException, Request

from app.services import llm_chat
from app.services.chat_tools import TOOL_IMPL, rule_chat

router = APIRouter()


@router.post("/api/chat")
def chat(payload: dict, request: Request):
    """แชต: ใช้ AI (Groq) เรียบเรียงคำตอบจากเครื่องมือของระบบ ถ้าใช้ AI ไม่ได้ จะถอยไปใช้ระบบเดิม (จับชื่ออำเภอ)"""
    msg = str(payload.get("message", "")).strip()
    if not msg:
        raise HTTPException(400, "message ว่าง")
    if len(msg) > llm_chat.MAX_MESSAGE_CHARS:
        raise HTTPException(400, f"ข้อความยาวเกิน {llm_chat.MAX_MESSAGE_CHARS} ตัวอักษร")
    if llm_chat.enabled():
        # หลัง proxy (เช่น Render) ใช้ IP จริงจาก X-Forwarded-For ถ้ามี
        fwd = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        client = fwd or (request.client.host if request.client else "unknown")
        if not llm_chat.check_rate(client):
            raise HTTPException(429, "ถามถี่เกินไป รอสักครู่แล้วลองใหม่")
        try:
            return {"reply": llm_chat.answer(msg, payload.get("history") or [], TOOL_IMPL), "mode": "ai"}
        except llm_chat.LLMUnavailable as e:
            print(f"[chat] AI ใช้ไม่ได้ ({e}) → ใช้ระบบสำรอง")
    out = rule_chat(payload)
    out["mode"] = "rule"
    return out
