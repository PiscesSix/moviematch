"""Proxy poster co cache: server tai anh thu nho tu Wikimedia mot lan (co User-Agent dung quy dinh, gioi han song song,
thu lai khi 429) roi phat lai kem Cache-Control dai. Trinh duyet khong goi thang Wikimedia nen khong bi chan 429."""
import os
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
import time
import urllib.error
import urllib.request
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, RedirectResponse

from app import ui

router = APIRouter()
CACHE = Path(os.getenv("POSTER_CACHE_DIR", Path(tempfile.gettempdir()) / "moviematch_posters"))
CACHE.mkdir(parents=True, exist_ok=True)
UA = "moviematch-student-project/1.0 (educational demo; poster cache)"
_pool = ThreadPoolExecutor(4, thread_name_prefix="poster")   # rieng, khong chiem threadpool cua ung dung
_lock = threading.Lock()
_fail: dict[str, float] = {}   # khoa -> thoi diem that bai (khong thu lai ngay)
BAKED = Path(__file__).resolve().parent.parent / "seed" / "posters"   # poster dong goi san trong Git
HEADERS = {"Cache-Control": "public, max-age=2592000, immutable"}


def _download(url: str) -> bytes:
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=12) as r:
                data = r.read()
                if r.headers.get_content_type().startswith("image/") and data:
                    return data
                raise ValueError("khong phai anh")
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 404:
                break
            time.sleep(min(float(e.headers.get("Retry-After") or 1.5 * (attempt + 1)), 6))
        except Exception as e:  # mang cham / het gio
            last = e
            time.sleep(1 + attempt)
    raise RuntimeError(str(last))


def fetch_to_cache(movie_id: int, s: str = "small") -> Path | None:
    """Tai poster vao cache (chay trong thread). Tra None neu that bai."""
    src = ui.POSTERS.get(movie_id)
    key = f"{movie_id}_{s}"
    f = CACHE / f"{key}.img"
    if f.exists():
        return f
    if not src or time.time() - _fail.get(key, 0) < 120:
        return None
    for url in (ui.thumb(src, 500 if s == "big" else 330), src):    # thu thumb truoc, anh goc neu loi
        try:
            data = _download(url)
        except RuntimeError:
            continue
        tmp = f.with_suffix(f".{threading.get_ident()}.tmp")
        tmp.write_bytes(data)
        tmp.replace(f)
        return f
    _fail[key] = time.time()
    return None


@router.get("/poster/{movie_id}", include_in_schema=False)
async def poster(movie_id: int, s: str = Query(default="small", pattern="^(small|big)$")):
    if movie_id not in ui.POSTERS:
        raise HTTPException(404)
    baked = BAKED / f"{movie_id}_{s}.jpg"
    if baked.exists():
        return FileResponse(baked, media_type="image/jpeg", headers=HEADERS)
    f = CACHE / f"{movie_id}_{s}.img"
    if f.exists():
        return FileResponse(f, media_type="image/jpeg", headers=HEADERS)
    # Chua co trong cache: khong bat trinh duyet cho server tai. Chuyen thang toi ban thu nho cua Wikimedia
    # (CDN nhanh), dong thoi tai nen vao cache de lan sau phat truc tiep tu server.
    _pool.submit(fetch_to_cache, movie_id, s)
    return RedirectResponse(ui.thumb(ui.POSTERS[movie_id], 500 if s == "big" else 330),
                            status_code=302, headers={"Cache-Control": "public, max-age=600"})


def prewarm(ids: list[int]) -> None:
    """Tai truoc poster cua cac phim hien o trang chu (chay nen luc khoi dong)."""
    def run():
        for i in ids:
            for s in ("big", "small") if i in ids[:5] else ("small",):
                fetch_to_cache(i, s)
                time.sleep(0.15)
    threading.Thread(target=run, daemon=True, name="poster-prewarm").start()
