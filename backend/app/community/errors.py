"""ข้อผิดพลาดของ API ชุมชน → ตอบกลับเป็น {"error": "ข้อความ"} (ดู main.py)"""


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message
