from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from dotenv import load_dotenv
import os

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL 未設定：請在 .env 或部署平台的環境變數中設定")

# Railway / Heroku 有時提供開頭為 postgres:// 的連線字串，
# 但 SQLAlchemy 2.0 只接受 postgresql://，這裡自動修正以免部署啟動失敗。
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

# 雲端資料庫的閒置連線可能被中斷，pool_pre_ping 會在借出連線前先測試，
# 避免拿到失效連線而報錯。
engine = create_engine(DATABASE_URL, pool_pre_ping=True)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
