from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.sql import func
from database import Base

class User(Base):
    __tablename__ = "users"

    id         = Column(Integer, primary_key=True, index=True)
    name       = Column(String, nullable=False)
    email      = Column(String, unique=True, index=True, nullable=False)
    password   = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class Bookmark(Base):
    __tablename__ = "bookmarks"

    id           = Column(Integer, primary_key=True, index=True)
    user_id      = Column(Integer, ForeignKey("users.id"), nullable=False)
    article_id   = Column(Integer, nullable=False)
    title        = Column(String, nullable=False)
    description  = Column(String, default="")
    cover        = Column(String, default="")
    url          = Column(String, default="")
    author_name  = Column(String, default="")
    reading_time = Column(Integer, default=0)
    created_at   = Column(DateTime(timezone=True), server_default=func.now())