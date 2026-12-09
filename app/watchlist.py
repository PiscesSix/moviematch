"""Danh sach 'xem sau' cua nguoi dung da dang nhap bang tai khoan trung tam (Hub Auth).

Du an nay KHONG luu mat khau: chi luu `user_sub` (id nguoi dung do Hub Auth cap) cung movie_id.
Khong co khoa ngoai toi movies de viec nap lai du lieu goi y (TRUNCATE) khong xoa danh sach cua nguoi dung.
"""
import os

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.hub_auth_client import HubAuthError, HubVerifier

verifier = HubVerifier()
PORTAL_URL = os.getenv("HUB_PORTAL_URL", "https://psix-hub-portal.onrender.com").rstrip("/")
AUTH_URL = os.getenv("HUB_AUTH_URL", "https://psix-hub-auth.onrender.com").rstrip("/")  # dich vu dang nhap doc lap
router = APIRouter(prefix="/api", tags=["Tai khoan chung"])

DDL = text("""
    CREATE TABLE IF NOT EXISTS watchlist (
        user_sub TEXT NOT NULL,
        movie_id INTEGER NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        PRIMARY KEY (user_sub, movie_id)
    )
""")


def ensure_schema() -> None:
    with engine.begin() as conn:
        conn.execute(DDL)


def current_user(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Can dang nhap bang tai khoan chung", headers={"WWW-Authenticate": "Bearer"})
    try:
        return verifier.verify(authorization[7:].strip())
    except HubAuthError as exc:
        raise HTTPException(401, str(exc), headers={"WWW-Authenticate": "Bearer"}) from None


@router.get("/me")
def me(user: dict = Depends(current_user)):
    """Thong tin nguoi dung lay tu token do Hub Auth ky (khong truy van DB)."""
    return {"sub": user["sub"], "username": user.get("username"), "name": user.get("name"), "role": user.get("role")}


@router.get("/watchlist")
def list_watchlist(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT m.movie_id, m.title, m.genres, m.average_rating, m.rating_count, w.created_at
        FROM watchlist w JOIN movies m ON m.movie_id = w.movie_id
        WHERE w.user_sub = :sub ORDER BY w.created_at DESC
    """), {"sub": user["sub"]}).mappings().all()
    return {"count": len(rows), "items": [dict(r) for r in rows]}


@router.put("/watchlist/{movie_id}", status_code=204)
def add_watchlist(movie_id: int, user: dict = Depends(current_user), db: Session = Depends(get_db)):
    if db.execute(text("SELECT 1 FROM movies WHERE movie_id = :m"), {"m": movie_id}).first() is None:
        raise HTTPException(404, "Không tìm thấy phim.")
    count = db.execute(text("SELECT count(*) FROM watchlist WHERE user_sub = :s"), {"s": user["sub"]}).scalar_one()
    if count >= 200:
        raise HTTPException(409, "Danh sach toi da 200 phim.")
    db.execute(text("INSERT INTO watchlist (user_sub, movie_id) VALUES (:s, :m) ON CONFLICT DO NOTHING"),
               {"s": user["sub"], "m": movie_id})
    db.commit()


@router.delete("/watchlist/{movie_id}", status_code=204)
def remove_watchlist(movie_id: int, user: dict = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(text("DELETE FROM watchlist WHERE user_sub = :s AND movie_id = :m"), {"s": user["sub"], "m": movie_id})
    db.commit()
