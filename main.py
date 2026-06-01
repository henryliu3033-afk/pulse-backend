import os
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import user,bookmarks
from database import engine
from models import Base


load_dotenv()

app = FastAPI()

# 允許的前端來源由環境變數設定（逗號分隔），上線時加入正式網域
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

# 本機/快速啟動用：自動建表。正式環境改用 Alembic migration（alembic upgrade head）管理 schema。
Base.metadata.create_all(bind=engine)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(user.router, prefix="/users", tags=["users"])
app.include_router(bookmarks.router, prefix="/bookmarks", tags=["bookmarks"])

@app.get("/")
def root():
    return {"message": "Pulse Backend is running"}