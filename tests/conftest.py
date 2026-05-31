"""
測試設定：
- 用 in-memory SQLite（StaticPool 讓多連線共用同一個記憶體 DB）取代 PostgreSQL，
  測試不依賴外部資料庫、跑得快、彼此隔離。
- 用 fakeredis 取代真實 Redis，讓快取路徑也被測到但不需要外部服務。
- 透過 FastAPI 的 dependency_overrides 把 get_db 換成測試用 Session。
"""
import os

# 在 import app 之前先給必要環境變數，避免 auth.py / database.py 在載入時報錯
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("SECRET_KEY", "test_secret_key_for_pytest")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")

import pytest
import fakeredis
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

import database
import models  # noqa: F401  讓 model 註冊到 Base.metadata
import cache
import main
from database import Base, get_db

# 共用的 in-memory 測試引擎
# 用檔案型 sqlite：允許多個獨立連線（測試中需要另開 session 直接查 DB）
_DB_PATH = "/tmp/pt_pulse_test.db"
_engine = create_engine(
    f"sqlite:///{_DB_PATH}",
    connect_args={"check_same_thread": False},
)
TestingSessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False)


def _override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client():
    # 每個測試重建乾淨的資料表，確保隔離
    Base.metadata.drop_all(bind=_engine)
    Base.metadata.create_all(bind=_engine)
    # 用 fakeredis 取代快取 client（清空狀態）
    cache._client = fakeredis.FakeRedis(decode_responses=True)
    main.app.dependency_overrides[get_db] = _override_get_db
    with TestClient(main.app) as c:
        yield c
    main.app.dependency_overrides.clear()


@pytest.fixture
def auth_headers(client):
    """註冊並登入一個使用者，回傳帶 JWT 的 header。"""
    client.post("/users/register", json={
        "name": "Tester", "email": "tester@example.com", "password": "pw123456",
    })
    res = client.post("/users/login", json={
        "email": "tester@example.com", "password": "pw123456",
    })
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
