"""
Redis 快取層。
設計重點：
- 快取是「加速」而非「資料來源」，所以全部 best-effort：
  Redis 掛掉時自動跳過快取、改走資料庫，不讓使用者請求失敗。
- 採 cache-aside（旁路快取）模式：讀取時 miss 才回填，
  寫入/刪除時主動讓對應 key 失效，避免髒資料。
"""
import os
import json
import redis
from dotenv import load_dotenv

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
TTL_SECONDS = 300  # 書籤列表快取 5 分鐘

try:
    _client = redis.from_url(REDIS_URL, decode_responses=True, socket_connect_timeout=1)
    _client.ping()
    _available = True
except Exception:
    # 連不上 Redis 也不擋啟動，之後每次操作都會被 try/except 接住
    _client = None
    _available = False


def _key(user_id: int) -> str:
    return f"bookmarks:{user_id}"


def get_bookmarks(user_id: int):
    """命中回傳 list，未命中或 Redis 不可用回傳 None。"""
    if not _client:
        return None
    try:
        cached = _client.get(_key(user_id))
        return json.loads(cached) if cached else None
    except Exception:
        return None


def set_bookmarks(user_id: int, data: list):
    if not _client:
        return
    try:
        _client.set(_key(user_id), json.dumps(data, default=str), ex=TTL_SECONDS)
    except Exception:
        pass


def invalidate(user_id: int):
    """寫入/刪除後讓該使用者的書籤快取失效。"""
    if not _client:
        return
    try:
        _client.delete(_key(user_id))
    except Exception:
        pass
