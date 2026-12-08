from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app import bootstrap, watchlist
from app.queries import GET_MOVIE, GET_SIMILAR_MOVIES, SEARCH_MOVIES

BASE_DIR = Path(__file__).resolve().parent

@asynccontextmanager
async def lifespan(_: FastAPI):
    print(f"[bootstrap] {bootstrap.seed_if_empty()}")
    watchlist.ensure_schema()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="MovieMatch",
    description="He thong goi y phim MovieLens theo item-item collaborative filtering.",
    version="1.0.0",
)

app.include_router(watchlist.router)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")
templates.env.globals["portal_url"] = watchlist.PORTAL_URL


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home(
    request: Request,
    q: str = Query(default="", max_length=100),
    db: Session = Depends(get_db),
):
    movies = []
    clean_query = q.strip()
    if clean_query:
        movies = db.execute(
            SEARCH_MOVIES,
            {"pattern": f"%{clean_query}%", "limit": 20},
        ).mappings().all()

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"query": clean_query, "movies": movies},
    )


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
        raise HTTPException(status_code=404, detail="Khong tim thay phim.")

    recommendations = db.execute(
        GET_SIMILAR_MOVIES,
        {"movie_id": movie_id, "limit": 20},
    ).mappings().all()

    return templates.TemplateResponse(
        request=request,
        name="recommendations.html",
        context={"movie": movie, "recommendations": recommendations},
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


@app.get("/api/movies/{movie_id}/similar", tags=["Recommendations"])
def similar_movies_api(
    movie_id: int,
    limit: int = Query(default=20, ge=1, le=20),
    db: Session = Depends(get_db),
):
    movie = db.execute(GET_MOVIE, {"movie_id": movie_id}).mappings().first()
    if movie is None:
        raise HTTPException(status_code=404, detail="Khong tim thay phim.")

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


@app.get("/health", include_in_schema=False)
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected", "sso": watchlist.verifier.enabled}
