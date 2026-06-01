from fastapi import APIRouter, HTTPException, Depends, Request
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr
from database import get_db
from models import User
from auth import create_access_token
import bcrypt
import ratelimit

router = APIRouter()

LOGIN_LIMIT = 10      # 每個 IP
LOGIN_WINDOW = 60     # 60 秒內


class UserRegister(BaseModel):
    name: str
    email: EmailStr
    password: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


def login_rate_limit(request: Request):
    """以 IP 為單位限流，防止登入端點被暴力嘗試密碼。"""
    ip = request.client.host if request.client else "unknown"
    if not ratelimit.allow(f"rl:login:{ip}", LOGIN_LIMIT, LOGIN_WINDOW):
        raise HTTPException(status_code=429, detail="登入嘗試過於頻繁，請稍後再試")


@router.post("/register")
def register(user: UserRegister, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == user.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email 已經被註冊過了")

    hashed = bcrypt.hashpw(user.password.encode("utf-8"), bcrypt.gensalt())
    new_user = User(name=user.name, email=user.email, password=hashed.decode("utf-8"))
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"message": "註冊成功", "id": new_user.id}


@router.post("/login")
def login(user: UserLogin, db: Session = Depends(get_db), _rl: None = Depends(login_rate_limit)):
    existing = db.query(User).filter(User.email == user.email).first()
    if not existing:
        raise HTTPException(status_code=400, detail="Email 不存在")

    if not bcrypt.checkpw(user.password.encode("utf-8"), existing.password.encode("utf-8")):
        raise HTTPException(status_code=400, detail="密碼錯誤")

    token = create_access_token({"sub": str(existing.id)})
    return {
        "message": "登入成功",
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": existing.id, "name": existing.name, "email": existing.email},
    }
