"""Background tasks (enterprise-only).

ทุก task ใน module นี้ run ใน FastAPI ``lifespan()`` พร้อมระบบ feature flag
ผ่าน env var เพื่อให้ rollback ทันทีได้ตอน production.
"""
