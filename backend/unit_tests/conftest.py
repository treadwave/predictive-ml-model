import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://unit:unit@localhost:1/unit")
os.environ.setdefault("RUL_WARNING", "75")
os.environ.setdefault("RUL_CRITICAL", "30")
os.environ.setdefault("RUL_CLIP", "125")
os.environ.setdefault("JWT_SECRET", "unit-test-secret-0123456789abcdefghij")
