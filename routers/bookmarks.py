from fastapi import APIRouter, HTTPException, Depends, Header, Query
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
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
def get_bookmarks(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    # 先查 Redis（cache-aside），快取整份列表後再於記憶體分頁
    cached = cache.get_bookmarks(user_id)
    if cached is None:
        rows = db.query(Bookmark).filter(Bookmark.user_id == user_id).all()
        cached = [_serialize(bm) for bm in rows]
        cache.set_bookmarks(user_id, cached)
    return cached[offset:offset + limit]


@router.post("")
def add_bookmark(data: BookmarkIn, db: Session = Depends(get_db), user_id: int = Depends(get_current_user_id)):
    bm = Bookmark(user_id=user_id, **data.model_dump())
    db.add(bm)
    try:
        db.commit()
    except IntegrityError:
        # 由 (user_id, article_id) unique 約束擋下重複收藏（含併發情況）
        db.rollback()
        raise HTTPException(status_code=400, detail="已經加入書籤了")
    db.refresh(bm)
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
