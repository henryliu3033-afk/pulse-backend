# Pulse Backend

> 科技媒體部落格 **PULSE** 的後端服務 — FastAPI + PostgreSQL + Redis
> A RESTful backend for a tech-media blog: user auth (JWT) and a per-user bookmark system with Redis caching.

**線上 API（Live）**：https://pulse-backend-production-daef.up.railway.app
**互動式 API 文件（Swagger）**：https://pulse-backend-production-daef.up.railway.app/docs

前端 Demo：https://pulse-omega-three.vercel.app ・ 前端原始碼：https://github.com/henryliu3033-afk/pulse

> 部署：後端 FastAPI 部署於 Railway（含 PostgreSQL 與 Redis 服務）；前端 React 部署於 Vercel。

---

## 這個專案在解決什麼問題

PULSE 前端從 DEV.to API 抓文章列表，但「使用者帳號」和「個人書籤」這種需要持久化、且要綁定使用者的資料，第三方 API 給不了。這個後端負責三件事：

1. **使用者註冊 / 登入** — 密碼用 bcrypt 雜湊，登入後發 JWT。
2. **個人書籤 CRUD** — 每個書籤綁定使用者，靠 JWT 辨識身分，不同使用者只看得到自己的。
3. **讀取加速** — 書籤列表是會被「重複讀、少量寫」的資料，加上 Redis 快取降低資料庫負載。

## 架構

```
Client (React)
   │  Authorization: Bearer <JWT>
   ▼
FastAPI ── routers/user.py        註冊・登入
        ├─ routers/bookmarks.py   書籤 CRUD（需登入）
        ├─ auth.py                JWT 簽發 / 驗證
        ├─ cache.py               Redis 快取層（cache-aside）
        ├─ ratelimit.py           Redis 限流（登入防暴力破解）
        ├─ models.py              SQLAlchemy ORM（User / Bookmark）
        └─ database.py            PostgreSQL 連線 / Session
   │                                  │
   ▼                                  ▼
 Redis（書籤列表快取）            PostgreSQL（持久化）
```

## 技術選型與理由

| 選擇 | 為什麼 |
|------|--------|
| **FastAPI** | 內建 Pydantic 驗證、自動產生 Swagger 文件、原生 async；開發快、型別安全。 |
| **PostgreSQL（關聯式）** | 書籤跟使用者是明確的一對多關聯，需要外鍵與一致性，關聯式資料庫比文件型更合適。 |
| **SQLAlchemy ORM** | 用 Python 物件操作資料表，避免手寫 SQL 字串拼接（也避開 SQL injection）。 |
| **Redis（快取）** | 書籤列表是典型「讀多寫少」，用 cache-aside 快取列表，命中時完全不碰 DB。 |
| **JWT（python-jose）** | 無狀態驗證，後端不用存 session，水平擴展容易。 |
| **bcrypt** | 業界標準的密碼雜湊，自帶 salt，能抵抗彩虹表。 |

## Redis 快取策略（這個專案的重點）

採 **cache-aside（旁路快取）**：

- **讀取** `GET /bookmarks`：先查 Redis key `bookmarks:{user_id}`。命中就直接回，**完全不碰資料庫**；未命中才查 DB，並把結果回填快取（TTL 5 分鐘）。
- **寫入 / 刪除** `POST` / `DELETE`：資料變動後**主動讓該使用者的快取失效**（`DELETE bookmarks:{user_id}`），確保下次讀到的是最新資料，不會有髒資料。
- **容錯**：快取是「加速」不是「資料來源」。`cache.py` 把所有 Redis 操作包在 try/except，**Redis 掛掉時自動跳過快取、改走資料庫**，使用者請求不會失敗。

> 設計取捨：因為加了 TTL + 寫入即失效，最壞情況下使用者看到的書籤資料延遲不超過一次寫入，且絕不會因快取造成資料遺失。

## 進階功能：分頁與限流

- **分頁**：`GET /bookmarks` 支援 `limit`（1–100，預設 20）與 `offset` 查詢參數，避免一次回傳整份列表；參數用 FastAPI `Query(ge=, le=)` 驗證，超出範圍回 422。
- **限流（rate limiting）**：登入端點以 Redis 固定視窗計數，每個 IP 60 秒內最多 10 次，超過回 **429**，防止密碼暴力破解。這是 Redis 在「快取」之外的第二個用途。Redis 不可用時放行（best-effort）。
- **唯一約束**：`(user_id, article_id)` 加上 DB unique 約束，由資料庫保證「同一使用者不重複收藏同一篇」，並在寫入時捕捉 `IntegrityError` 回 400，根除併發重複。

## API 端點

| Method | Path | 說明 | 需登入 |
|--------|------|------|:--:|
| POST | `/users/register` | 註冊（name / email / password） | – |
| POST | `/users/login` | 登入，回傳 JWT | – |
| GET | `/bookmarks?limit=&offset=` | 取得自己的書籤列表（走快取、支援分頁） | ✅ |
| POST | `/bookmarks` | 新增書籤 | ✅ |
| DELETE | `/bookmarks/{article_id}` | 移除書籤 | ✅ |

完整互動式文件啟動後在 `http://localhost:8000/docs`（Swagger UI）。

## 本機啟動

```bash
# 1. 安裝依賴
pip install -r requirements.txt

# 2. 設定環境變數
cp .env.example .env
# 編輯 .env，填入 DATABASE_URL、SECRET_KEY、REDIS_URL
# 產生 SECRET_KEY： python -c "import secrets;print(secrets.token_hex(32))"

# 3. 啟動（需先有 PostgreSQL 與 Redis 在跑）
uvicorn main:app --reload
```

啟動時 `Base.metadata.create_all` 會自動建立資料表（本機零設定快速啟動用）。

## 資料庫 Migration（Alembic）

正式環境以 **Alembic** 管理 schema 版本，而非僅靠 `create_all`：

```bash
alembic upgrade head                          # 套用至最新 schema
alembic revision --autogenerate -m "描述"     # 改了 models 後產生新 migration
alembic downgrade -1                          # 回退一版
```

`alembic/env.py` 直接讀取 `DATABASE_URL`（與 app 同源，含 `postgres://` 正規化），並以 `Base.metadata` 為比對來源；初始 migration 已涵蓋 `users`、`bookmarks` 兩表與 `(user_id, article_id)` unique 約束。`create_all` 保留作為本機快速啟動之用。

## 環境變數

| 變數 | 說明 |
|------|------|
| `DATABASE_URL` | PostgreSQL 連線字串 |
| `SECRET_KEY` | JWT 簽章密鑰（請用隨機 64 字元 hex，勿寫死在程式碼） |
| `REDIS_URL` | Redis 連線字串 |
| `ALLOWED_ORIGINS` | 允許的前端來源，逗號分隔（上線時加正式網域） |

`.env` 已列入 `.gitignore`，不會進版控；請參考 `.env.example`。

## 測試

以 pytest 撰寫整合測試，涵蓋 auth 與書籤的完整流程。測試用 **in-memory／檔案型 SQLite** 取代 PostgreSQL、**fakeredis** 取代 Redis，因此不依賴任何外部服務即可執行：

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest -q          # 18 個測試
```

覆蓋範圍：註冊／重複 email／email 格式驗證、登入成功與失敗、密碼確實為 bcrypt 雜湊（非明碼）、書籤新增／查詢／重複／刪除、未授權與壞 token 被擋、**不同使用者只看得到自己的書籤**、分頁參數驗證、以及登入限流（第 11 次回 429）。

> 寫測試時意外抓到一個真 bug：書籤列表在「快取未命中」時 `created_at` 由 FastAPI 序列化成 ISO 格式，但「命中快取」時回的是我自己 `str(datetime)` 存的格式，兩者不一致。已修正為統一輸出 `isoformat()`——這正是測試的價值。

---

## 面試可能會被問（我準備的答案）

**Q：為什麼這個專案用 PostgreSQL，不用 MongoDB？**
書籤和使用者是明確的一對多關聯，而且要保證「同一使用者不能重複收藏同一篇」這種一致性約束，關聯式資料庫的外鍵與 unique 條件天生適合。文件型資料庫在這裡反而要自己處理關聯。

**Q：Redis 快取和資料庫不一致怎麼辦？**
我用 cache-aside + 寫入即失效：任何 `POST/DELETE` 後立刻刪掉該使用者的快取 key，下次讀取會 miss 然後重新從 DB 回填。再加上 TTL 5 分鐘兜底。所以不一致視窗最多到下一次寫入，而且因為快取永遠不是寫入路徑，不會造成資料遺失。

**Q：如果 Redis 突然掛了，整個服務會壞嗎？**
不會。快取層所有操作都有 try/except，連不上就回 None，邏輯自動退回查資料庫。功能正常，只是少了加速。

**Q：JWT 放在哪？過期怎麼處理？**
前端放在 `Authorization: Bearer` header。Token 內含 `exp`，後端用 `datetime.now(timezone.utc)` 計算（避免時區 bug），過期 `jwt.decode` 會丟例外，被擋下回 401。

**Q：併發下兩個請求同時加同一個書籤會怎樣？**
已在 `(user_id, article_id)` 加上 DB unique 約束，由**資料庫層**保證唯一——即使兩個請求同時通過應用層檢查，第二筆寫入會違反約束、丟 `IntegrityError`，我在 `add_bookmark` 捕捉它並回 400。把唯一性交給資料庫，才是併發安全的正解（光靠「先查再寫」會有 race condition）。

## 已知可改進（誠實揭露）

- 已有 pytest 整合測試（18 個）；可再補上 token 過期等邊界案例。
- 可加 refresh token 機制延長登入體驗。
