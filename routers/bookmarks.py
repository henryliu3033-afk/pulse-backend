from fastapi import APIRouter, HTTPException, Depends, Header
from sqlalchemy.orm import Session
from pydantic import BaseModel
from database import get_db
from models import Bookmark
from auth import verify_token
import cache

router = APIRouter()


class BookmarkIn(BaseModel):
    article_id:   int
    title:        str
    description:  str = ""
    cover:        str = ""
    url:          str = ""
    author_name:  str = ""
    reading_time: int = 0


def get_current_user_id(authorization: str = Header(...)):
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未登入")
    token = authorization[7:]
    payload = verify_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Token 無效")
    return int(payload["sub"])


def _serialize(bm: Bookmark) -> dict:
    return {
        "id": bm.id,
        "user_id": bm.user_id,
        "article_id": bm.article_id,
        "title": bm.title,
        "description": bm.description,
        "cover": bm.cover,
        "url": bm.url,
        "author_name": bm.author_name,
        "reading_time": bm.reading_time,
        "created_at": bm.created_at.isoformat() if bm.created_at else None,
    }


@router.get("")
def get_bookmarks(db: Session = Depends(get_db), user_id: int = Depends(get_current_user_id)):
    # 1) 先查 Redis（cache-aside 讀取）
    cached = cache.get_bookmarks(user_id)
    if cached is not None:
        return cached

    # 2) Cache miss → 查資料庫
    rows = db.query(Bookmark).filter(Bookmark.user_id == user_id).all()
    data = [_serialize(bm) for bm in rows]

    # 3) 回填快取，下次同一使用者直接命中
    cache.set_bookmarks(user_id, data)
    return data


@router.post("")
def add_bookmark(data: BookmarkIn, db: Session = Depends(get_db), user_id: int = Depends(get_current_user_id)):
    existing = db.query(Bookmark).filter(
        Bookmark.user_id == user_id,
        Bookmark.article_id == data.article_id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="已經加入書籤了")

    bm = Bookmark(user_id=user_id, **data.model_dump())
    db.add(bm)
    db.commit()
    db.refresh(bm)

    # 資料變動 → 讓快取失效，避免讀到舊列表
    cache.invalidate(user_id)
    return _serialize(bm)


@router.delete("/{article_id}")
def remove_bookmark(article_id: int, db: Session = Depends(get_db), user_id: int = Depends(get_current_user_id)):
    bm = db.query(Bookmark).filter(
        Bookmark.user_id == user_id,
        Bookmark.article_id == article_id
    ).first()
    if not bm:
        raise HTTPException(status_code=404, detail="書籤不存在")
    db.delete(bm)
    db.commit()

    cache.invalidate(user_id)
    return {"message": "已移除書籤"}
