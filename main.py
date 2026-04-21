from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import user,bookmarks
from database import engine
from models import Base


app = FastAPI()

Base.metadata.create_all(bind=engine)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(user.router, prefix="/users", tags=["users"])
app.include_router(bookmarks.router, prefix="/bookmarks", tags=["bookmarks"])

@app.get("/")
def root():
    return {"message": "Pulse Backend is running"}