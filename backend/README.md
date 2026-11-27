# Backend (Python / FastAPI) — โมเดลแนะนำความเหมาะสมของพืช จ.ลำปาง
    pip install -r requirements.txt
    uvicorn main:app --host 127.0.0.1 --port 8000
เปิด http://127.0.0.1:8000/docs เพื่อลองเรียก API (ครั้งแรกจะฝึกโมเดลเอง ~6 วินาที แล้วเก็บ model.joblib)

| Endpoint | หน้าที่ |
|---|---|
| GET /api/health | เช็กสถานะ |
| GET /api/model/info, /api/model/options | ข้อมูลโมเดล, ตัวเลือกฟอร์ม |
| POST /api/predict | ใส่ดิน/ฝน -> คะแนน 10 พืชเรียงอันดับ |
| GET /api/tambons?amphoe= | พืชอันดับ 1–3 ของทุกตำบล |
| GET /api/tambons/suitability?amphoe=&tambon= | คะแนน 10 พืชของตำบล + สัดส่วนพื้นที่ที่เหมาะ |
| POST /api/chat | ตอบแชตจากผลโมเดล (พิมพ์ชื่ออำเภอ) |

เชื่อม frontend: ใน frontend/vite.config.js ตั้ง proxy `/api` -> http://127.0.0.1:8000


## โครงสร้างโค้ด
คำสั่งรัน, URL ของ API และตำแหน่งข้อมูล (`data/`, `storage/`, `model.joblib`, `.env`) เหมือนเดิมทั้งหมด

```
backend/
├── main.py                 สร้างแอป FastAPI, CORS, ตัวจัดการ error, รวม router ทุกตัว
├── app/
│   ├── config.py           ตำแหน่งโฟลเดอร์ + อ่าน backend/.env
│   ├── schemas.py          รูปแบบข้อมูลขาเข้า (PredictIn)
│   ├── reference.py        ตารางอ้างอิง: แหล่งน้ำ, รหัสอำเภอ, ชื่อเนื้อดิน
│   ├── ml/
│   │   ├── model.py        โหลดข้อมูล + ฝึก/โหลดโมเดล, predict_matrix, rank
│   │   └── dashboard.py    คำนวณข้อมูลหน้า Dashboard
│   ├── routers/            1 ไฟล์ = 1 กลุ่ม API
│   │   ├── system.py       GET /api/health
│   │   ├── model.py        /api/model/info, /api/model/options, POST /api/predict
│   │   ├── areas.py        /api/districts, /api/tambons, /api/tambons/suitability
│   │   ├── dashboard.py    /api/dashboard, /api/crop-stats
│   │   ├── chat.py         POST /api/chat
│   │   ├── auth.py         สมัคร / ล็อกอิน / Google / ออกจากระบบ
│   │   ├── profile.py      แก้ชื่อ / รูปโปรไฟล์ / รหัสผ่าน
│   │   ├── community.py    รายงานชุมชน + รูปแนบ
│   │   └── admin.py        แอดมินตรวจรายงาน
│   ├── services/
│   │   ├── chat_tools.py   ระบบตอบสำรอง + เครื่องมือที่ AI เรียกใช้
│   │   └── llm_chat.py     เชื่อม Groq
│   └── community/          ส่วนกลางของระบบสมาชิก
│       ├── store.py        อ่าน/เขียน storage/community.json
│       ├── security.py     รหัสผ่าน PBKDF2, โทเคน, ตรวจสิทธิ์, จำกัดความถี่
│       ├── images.py       ตรวจ/บันทึกรูป
│       ├── reports.py      ตรวจข้อมูลรายงาน + รูปแบบที่ส่งออก
│       ├── bootstrap.py    สร้างแอดมินคนแรก
│       ├── google_auth.py  ตรวจโทเคน Google
│       └── errors.py       ApiError
```
