"""Lay URL poster that tu Wikipedia (khong can API key) cho cac phim co >= 10 luot danh gia.

Ket qua: seed/posters.json {movie_id: url}. Chay mot lan ngoai tuyen; ung dung chi doc tep nay.
Poster thuoc ban quyen cua nha san xuat, chi dung de minh hoa (hotlink tu upload.wikimedia.org).
Chay lai se bo qua phim da xu ly.
"""
import csv
import json
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_gai = socket.getaddrinfo
socket.getaddrinfo = lambda h, p, f=0, *a, **k: _gai(h, p, socket.AF_INET, *a, **k)  # IPv6 cham/hong -> chi IPv4

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "seed" / "posters.json"
UA = "moviematch-student-project/1.0 (poster lookup, low rate)"
_TITLE_RE = re.compile(r"^(?P<name>.*?)\s*\((?P<year>\d{4})\)\s*$")
_ART_RE = re.compile(r"^(?P<rest>.*), (?P<art>The|A|An|Le|La|Les|Il|Der|Die|Das|El|Los|Las)$")


def split_title(raw):
    m = _TITLE_RE.match(raw)
    name, year = (m["name"], m["year"]) if m else (raw, None)
    a = _ART_RE.match(name)
    return (f"{a['art']} {a['rest']}" if a else name), year


def _get(u: str):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=10) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(min(float(e.headers.get("Retry-After") or 10 * (attempt + 1)), 60))
        except Exception:
            time.sleep(2 * (attempt + 1))
    raise RuntimeError("bi gioi han toc do / loi mang: " + u)


def summary(title: str):
    return _get("https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(title.replace(" ", "_"), safe="()_,'!"))


def candidates(raw: str):
    name, year = split_title(raw)
    if re.search(r"\(.*\)$", name) and not name.startswith("("):
        name = re.sub(r"\s*\([^)]*\)\s*$", "", name)
    extra = [f"{name} ({year} {k} film)" for k in ("Disney", "American", "British", "French", "animated")] if year else []
    return name, year, ([f"{name} ({year} film)"] if year else []) + extra + [f"{name} (film)", name]


def existing(titles):
    """Hoi 1 lan (action API, <= 50 tieu de) xem trang nao ton tai de khong ban 404 vao REST."""
    out = set()
    for i in range(0, len(titles), 50):
        chunk = titles[i:i + 50]
        d = _get("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
            {"action": "query", "format": "json", "redirects": 1, "titles": "|".join(chunk)}))
        if not d:
            out.update(chunk)
            continue
        q = d.get("query", {})
        norm = {n["from"]: n["to"] for n in q.get("normalized", [])}
        redir = {r["from"]: r["to"] for r in q.get("redirects", [])}
        ok = {p["title"] for p in q.get("pages", {}).values() if "missing" not in p}
        for t in chunk:
            t2 = norm.get(t, t)
            t2 = redir.get(t2, t2)
            if t2 in ok:
                out.add(t)
    return out


def find(raw: str, exists=None):
    name, year, cands = candidates(raw)
    for c in cands:
        if exists is not None and c not in exists:
            continue
        d = summary(c)
        if not d or d.get("type") != "standard":
            continue
        text = ((d.get("description") or "") + " " + (d.get("extract") or "")[:400]).lower()
        if "film" not in text and "movie" not in text:
            continue
        if year and year not in text and c == name:   # ten tran: bat buoc khop nam
            continue
        t = (d.get("thumbnail") or {}).get("source")
        if t:
            return t.split("?")[0]
    return None


def _safe(r, ex_set):
    try:
        return find(r["title"], ex_set)
    except RuntimeError:
        return "ERR"   # khong ghi nhan: lan chay sau se thu lai


def main():
    rows = [r for r in csv.DictReader(open(ROOT / "data" / "movies_ready.csv", encoding="utf-8")) if int(r["rating_count"]) >= 10]
    done = {k: v for k, v in (json.loads(OUT.read_text()) if OUT.exists() else {}).items() if v}  # thu lai phim chua co poster
    todo = [r for r in rows if r["movie_id"] not in done]
    todo.sort(key=lambda r: -int(r["rating_count"]))  # phim nhieu nguoi xem (hay hien thi) truoc
    print(len(rows), "phim,", len(todo), "can lay", flush=True)
    n = 0
    for i in range(0, len(todo), 40):
        batch = todo[i:i + 40]
        try:
            ex_set = existing([c for r in batch for c in candidates(r["title"])[2]])
        except RuntimeError:
            time.sleep(60)
            continue
        with ThreadPoolExecutor(2) as ex:
            for r, url in zip(batch, ex.map(lambda r: _safe(r, ex_set), batch)):
                if url != "ERR":
                    done[r["movie_id"]] = url
        n += len(batch)
        time.sleep(2)  # lich su voi may chu
        OUT.write_text(json.dumps(done))
        print(n, sum(bool(v) for v in done.values()), flush=True)
    print("xong:", sum(bool(v) for v in done.values()), "/", len(done))


main()
