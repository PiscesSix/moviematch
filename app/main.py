import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_db
from app import bootstrap, posters, ui, watchlist
from app.queries import GET_MOVIE, GET_SIMILAR_MOVIES, SEARCH_MOVIES

BASE_DIR = Path(__file__).resolve().parent

@asynccontextmanager
async def lifespan(_: FastAPI):
    print(f"[bootstrap] {bootstrap.seed_if_empty()}")
    watchlist.ensure_schema()
    try:  # tai truoc poster trang chu de lan dau mo trang khong bi cho
        with SessionLocal() as db:
            sec = ui.home_sections(db)
        ids = [m["movie_id"] for k in ("hero", "popular", "top", "newest") for m in sec[k]]
        ids += [m["movie_id"] for r in sec["genre_rows"].values() for m in r]
        if os.getenv("POSTER_PREWARM", "1") != "0":
            posters.prewarm(list(dict.fromkeys(ids)))
    except Exception as exc:  # khong de loi khoi dong vi poster
        print(f"[prewarm] bo qua: {exc}")
    yield


app = FastAPI(
    lifespan=lifespan,
    title="MovieMatch",
    description="He thong goi y phim MovieLens theo item-item collaborative filtering.",
    version="1.0.0",
)

app.include_router(watchlist.router)
app.include_router(posters.router)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")
templates.env.globals["portal_url"] = watchlist.PORTAL_URL
templates.env.globals["auth_url"] = watchlist.AUTH_URL
templates.env.filters["vi"] = ui.vi


@app.get("/favicon.ico", include_in_schema=False)
def favicon_ico():
    return FileResponse(BASE_DIR / "static" / "favicon-192.png", media_type="image/png",
                        headers={"Cache-Control": "public, max-age=86400"})


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home(request: Request, q: str = Query(default="", max_length=100), db: Session = Depends(get_db)):
    if q.strip():
        return RedirectResponse(f"/browse?q={q.strip()}", status_code=303)
    return templates.TemplateResponse(request=request, name="index.html",
                                      context={"s": ui.home_sections(db), "genres": ui.genres(db)})


@app.get("/browse", response_class=HTMLResponse, include_in_schema=False)
def browse_page(
    request: Request,
    q: str = Query(default="", max_length=100),
    genre: str = Query(default="", max_length=30),
    sort: str = Query(default="popular", pattern="^(popular|rating|newest)$"),
    page: int = Query(default=1, ge=1, le=500),
    db: Session = Depends(get_db),
):
    movies, total = ui.browse(db, genre=genre or None, q=q.strip(), sort=sort, page=page)
    pages = max(1, -(-total // ui.PAGE_SIZE))
    return templates.TemplateResponse(request=request, name="browse.html", context={
        "movies": movies, "total": total, "q": q.strip(), "genre": genre, "sort": sort, "page": page,
        "pages": pages, "genres": ui.genres(db)})


@app.get(
    "/recommendations/{movie_id}",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def recommendation_page(
    request: Request,
    movie_id: int,
    db: Session = Depends(get_db),
):
    movie = db.execute(GET_MOVIE, {"movie_id": movie_id}).mappings().first()
    if movie is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy phim.")

    recommendations = db.execute(
        GET_SIMILAR_MOVIES,
        {"movie_id": movie_id, "limit": 20},
    ).mappings().all()

    return templates.TemplateResponse(
        request=request,
        name="recommendations.html",
        context={"movie": ui.decorate(movie), "recommendations": [ui.decorate(r) for r in recommendations]},
    )


@app.get("/api/movies", tags=["Movies"])
def search_movies_api(
    q: str = Query(min_length=1, max_length=100),
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        SEARCH_MOVIES,
        {"pattern": f"%{q.strip()}%", "limit": limit},
    ).mappings().all()
    return [dict(row) for row in rows]


@app.get("/api/movies/batch", tags=["Movies"])
def movies_batch_api(ids: str = Query(max_length=1200, description="movie_id cach nhau boi dau phay"),
                     db: Session = Depends(get_db)):
    """Thong tin nhieu phim (toi da 100) - dung cho danh sach xem sau o che do khach."""
    wanted = [int(x) for x in ids.split(",") if x.strip().isdigit()][:100]
    if not wanted:
        return []
    rows = db.execute(text("SELECT movie_id, title, genres, average_rating, rating_count FROM movies "
                           "WHERE movie_id = ANY(:ids)"), {"ids": wanted}).mappings().all()
    by_id = {r["movie_id"]: ui.public(ui.decorate(r)) for r in rows}
    return [by_id[i] for i in wanted if i in by_id]


@app.get("/api/suggest", tags=["Movies"])
def suggest_api(q: str = Query(min_length=1, max_length=100), db: Session = Depends(get_db)):
    """Goi y khi go tim kiem (phim >= 10 luot danh gia)."""
    movies, _ = ui.browse(db, q=q.strip(), sort="popular", size=6)
    return [ui.public(m) for m in movies]


@app.get("/api/movies/{movie_id}/similar", tags=["Recommendations"])
def similar_movies_api(
    movie_id: int,
    limit: int = Query(default=20, ge=1, le=20),
    db: Session = Depends(get_db),
):
    movie = db.execute(GET_MOVIE, {"movie_id": movie_id}).mappings().first()
    if movie is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy phim.")

    rows = db.execute(
        GET_SIMILAR_MOVIES,
        {"movie_id": movie_id, "limit": limit},
    ).mappings().all()
    return {
        "movie": dict(movie),
        "recommendations": [dict(row) for row in rows],
    }


@app.get("/watchlist", response_class=HTMLResponse, include_in_schema=False)
def watchlist_page(request: Request):
    return templates.TemplateResponse(request=request, name="watchlist.html", context={})


@app.get("/ready", tags=["He thong"])
def ready(db: Session = Depends(get_db)):
    """Readiness chuan (DA1-DA4): 200 khi DB ket noi va da co du lieu goi y, 503 neu chua."""
    try:
        n = db.execute(text("SELECT count(*) FROM movie_similarities")).scalar_one()
    except Exception:
        n = 0
    return JSONResponse(status_code=200 if n else 503, content={"ready": bool(n), "similarity_rows": n})


@app.get("/model/info", tags=["He thong"])
def model_info(db: Session = Depends(get_db)):
    """Model card chuan chung DA1-DA4. DA4 khong co mo hinh chay luc runtime: du lieu goi y tinh ngoai tuyen."""
    movies, sims, with_recs = db.execute(text(
        "SELECT (SELECT count(*) FROM movies), (SELECT count(*) FROM movie_similarities), "
        "(SELECT count(DISTINCT movie_id) FROM movie_similarities)")).one()
    return {"service": "da4-moviematch", "model_name": "item-item adjusted cosine + significance weighting",
            "model_version": "offline-v1", "runs_at_runtime": False,
            "params": {"MIN_RATINGS_PER_MOVIE": 10, "MIN_COMMON_RATERS": 3, "SIGNIFICANCE_THRESHOLD": 10,
                       "CANDIDATE_K": 60, "FINAL_K": 20},
            "data": {"source": "MovieLens Latest Small", "movies": movies, "similarity_rows": sims,
                     "movies_with_recommendations": with_recs}}


@app.get("/health", include_in_schema=False)
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected", "sso": watchlist.verifier.enabled}
