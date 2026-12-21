"""Ham ho tro giao dien: tach nam khoi tieu de, poster sinh bang CSS, cache nho cho trang chu."""
import hashlib
import json
import re
import time
from pathlib import Path

from sqlalchemy.orm import Session

from app.queries import GENRE_COUNTS, browse_sql

MIN_RATINGS = 10
PAGE_SIZE = 24
_TITLE_RE = re.compile(r"^(?P<name>.*?)\s*\((?P<year>\d{4})\)\s*$")
_ARTICLE_RE = re.compile(r"^(?P<rest>.*), (?P<art>The|A|An|Le|La|Les|Il|Der|Die|Das|El|Los|Las)$")

# mau chu dao theo the loai dau tien (hue 0-360) de poster co hinh anh rieng
GENRE_HUE = {"Action": 8, "Adventure": 28, "Animation": 190, "Children": 160, "Comedy": 45, "Crime": 345,
             "Documentary": 120, "Drama": 265, "Fantasy": 300, "Film-Noir": 220, "Horror": 355, "IMAX": 205,
             "Musical": 320, "Mystery": 250, "Romance": 330, "Sci-Fi": 215, "Thriller": 275, "War": 90, "Western": 25}


def _load_posters() -> dict[int, str]:
    f = Path(__file__).resolve().parent.parent / "seed" / "posters.json"
    try:
        return {int(k): v for k, v in json.loads(f.read_text()).items() if v}
    except (OSError, ValueError):
        return {}


BACKDROPS = {int(p.stem) for p in (Path(__file__).resolve().parent / "static" / "backdrops").glob("*.jpg") if p.stem.isdigit()}
POSTERS = _load_posters()  # movie_id -> URL poster (scripts/fetch_posters.py); thieu thi dung poster CSS


def split_title(raw: str) -> tuple[str, str | None]:
    """'Matrix, The (1999)' -> ('The Matrix', '1999')."""
    m = _TITLE_RE.match(raw)
    name, year = (m["name"], m["year"]) if m else (raw, None)
    # tieu de phu "Name (Alias)" giu nguyen; chi dao mao tu o cuoi phan chinh
    a = _ARTICLE_RE.match(name)
    if a:
        name = f"{a['art']} {a['rest']}"
    return name, year


def poster_style(movie_id: int, genres: str) -> str:
    """Gradient on dinh theo (movie_id, the loai): cung phim luon cung mau."""
    first = (genres or "").split("|")[0]
    base = GENRE_HUE.get(first, 230)
    h = int(hashlib.md5(str(movie_id).encode()).hexdigest()[:4], 16)
    h1 = (base + (h % 90) - 45) % 360
    h2 = (h1 + 35 + (h >> 4) % 40) % 360
    angle = 140 + (h % 60)
    return f"--a:hsl({h1} 70% 38%);--b:hsl({h2} 75% 18%);--ang:{angle}deg"


_THUMB_RE = re.compile(r"^(https://upload\.wikimedia\.org/wikipedia/[a-z]+)/([0-9a-f]/[0-9a-f]{2}/[^/]+\.(?:jpe?g|png))$", re.I)


def thumb(url: str | None, width: int = 330) -> str | None:
    """Poster goc tu Wikimedia nang ~100-400 KB; dung ban thu nho 330px (~50 KB) cho luoi/hang phim."""
    if not url:
        return None
    m = _THUMB_RE.match(url)
    return f"{m[1]}/thumb/{m[2]}/{width}px-{m[2].rsplit('/', 1)[1]}" if m else url


def decorate(row) -> dict:
    d = dict(row)
    d["name"], parsed_year = split_title(d["title"])
    d["year"] = d.get("year") or parsed_year
    has = d["movie_id"] in POSTERS
    d["poster_url"] = f"/poster/{d['movie_id']}" if has else None      # server tai + cache, tranh 429 cua Wikimedia
    d["poster_big"] = f"/poster/{d['movie_id']}?s=big" if has else None
    d["backdrop"] = f"/static/backdrops/{d['movie_id']}.jpg" if d["movie_id"] in BACKDROPS else None
    d["style"] = poster_style(d["movie_id"], d["genres"])
    d["genre_list"] = [g for g in d["genres"].split("|") if g and g != "(no genres listed)"]
    return d


def public(d: dict) -> dict:
    """Truong gon cho JSON (goi y tim kiem, danh sach xem sau cua khach)."""
    out = {k: d.get(k) for k in ("movie_id", "name", "year", "genre_list", "average_rating", "rating_count", "poster_url", "style")}
    out["genre_vi"] = vi(d["genre_list"][0]) if d.get("genre_list") else ""
    return out


def browse(db: Session, *, genre: str | None = None, q: str = "", sort: str = "popular",
           page: int = 1, size: int = PAGE_SIZE, min_ratings: int = MIN_RATINGS) -> tuple[list[dict], int]:
    params = {"min_ratings": min_ratings, "limit": size, "offset": (max(page, 1) - 1) * size}
    if genre:
        params["genre_pattern"] = f"%|{genre}|%"
    if q:
        params["pattern"] = f"%{q}%"
    rows = db.execute(browse_sql(bool(genre), bool(q), sort), params).mappings().all()
    return [decorate(r) for r in rows], (rows[0]["total"] if rows else 0)


_cache: dict = {}


def cached(key: str, ttl: int, fn):
    """Cache trong bo nho (1 worker): trang chu khong truy van lai moi request."""
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    value = fn()
    _cache[key] = (time.time(), value)
    return value


def genres(db: Session) -> list[dict]:
    return cached("genres", 600, lambda: [dict(r) for r in db.execute(GENRE_COUNTS, {"min_ratings": MIN_RATINGS}).mappings().all()])


def home_sections(db: Session) -> dict:
    def build():
        popular, _ = browse(db, sort="popular", size=14)
        top, _ = browse(db, sort="rating", size=14, min_ratings=50)
        newest, _ = browse(db, sort="newest", size=14)
        rows = {}
        for g in ("Action", "Comedy", "Animation", "Sci-Fi", "Drama", "Romance", "Thriller"):
            rows[g], _ = browse(db, genre=g, sort="popular", size=14)
        return {"hero": popular[:5], "popular": popular, "top": top, "newest": newest, "genre_rows": rows}
    return cached("home", 600, build)


GENRE_VI = {
    "Action": "Hành động", "Adventure": "Phiêu lưu", "Animation": "Hoạt hình", "Children": "Thiếu nhi",
    "Comedy": "Hài", "Crime": "Hình sự", "Documentary": "Tài liệu", "Drama": "Chính kịch",
    "Fantasy": "Giả tưởng", "Film-Noir": "Phim đen", "Horror": "Kinh dị", "IMAX": "IMAX",
    "Musical": "Ca nhạc", "Mystery": "Bí ẩn", "Romance": "Lãng mạn", "Sci-Fi": "Khoa học viễn tưởng",
    "Thriller": "Giật gân", "War": "Chiến tranh", "Western": "Cao bồi", "(no genres listed)": "Chưa phân loại",
}


def vi(genre):
    """Tên thể loại tiếng Việt (giá trị trong URL/CSDL vẫn là tiếng Anh)."""
    return GENRE_VI.get(genre, genre)
