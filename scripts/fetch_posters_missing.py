"""Bo sung poster cho phim con thieu: tim bang Wikipedia Search (en, roi fr/it/de/es/ja), thu tung ten phu trong ngoac,
lay anh dai dien (infobox) cua trang phim. Ghi vao seed/posters.json. Chay tuan tu, co nghi giua cac yeu cau.
"""
import csv
import gzip
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "seed" / "posters.json"
UA = "moviematch-student-project/1.0 (educational demo; poster lookup, low rate)"
LANGS = ["en", "fr", "it", "de"]
YEAR = re.compile(r"\((\d{4})\)\s*$")
ART = re.compile(r"^(?P<rest>.*), (?P<art>The|A|An|Le|La|Les|Il|Der|Die|Das|El|Los|Las|L')$")


BLOCKED_UNTIL = 0.0   # khi Wikimedia tra 429, tam bo qua Wikipedia thay vi cho lau


def get(url):
    global BLOCKED_UNTIL
    while "wikipedia.org" in url and time.time() < BLOCKED_UNTIL:
        time.sleep(15)      # bi 429: cho het thoi gian khoa roi thu lai
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=10) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            BLOCKED_UNTIL = time.time() + 240
    except Exception:
        pass
    return None


def names(title):
    m = YEAR.search(title)
    year = m[1] if m else None
    body = YEAR.sub("", title).strip()
    groups = re.findall(r"\(([^)]*)\)", body)
    main = re.sub(r"\s*\([^)]*\)", "", body).strip()
    out = []
    for n in [main] + [re.sub(r"^a\.k\.a\.\s*", "", g).strip() for g in groups]:
        a = ART.match(n)
        n = f"{a['art']} {a['rest']}" if a and a["art"] != "L'" else n
        if n and n not in out and not n.lower().startswith("a.k.a"):
            out.append(n)
    return out, year


def _pick(pages, year, n=None):
    for p in sorted(pages.values(), key=lambda p: p.get("index", 0)):
        img = ((p.get("original") or {}).get("source") or "").split("?")[0]
        text = p.get("extract") or ""
        if not re.search(r"\.(jpe?g|png)$", img, re.I) or "missing" in p:
            continue
        if not re.search(r"film|movie|cin[eé]ma|filme|pel[ií]cula|\u6620\u753b|\u30a2\u30cb\u30e1|\u96fb\u5f71", text + p.get("title", ""), re.I):
            continue
        if year and not any(str(int(year) + d) in text for d in (-1, 0, 1)) and f"({year}" not in p.get("title", ""):
            continue
        return img
    return None


def find(title):
    ns, year = names(title)
    base = {"action": "query", "format": "json", "prop": "pageimages|extracts", "piprop": "original", "pilicense": "any",
            "exintro": 1, "explaintext": 1, "exchars": 500, "exlimit": "max", "redirects": 1}
    for lang in LANGS:
        cands = []
        for n in ns[:3]:
            cands += ([f"{n} ({year} film)"] if year else []) + [f"{n} (film)", n]
        d = get(f"https://{lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode({**base, "titles": "|".join(dict.fromkeys(cands))}))
        time.sleep(1.5)
        if (u := _pick((d or {}).get("query", {}).get("pages", {}), year)):
            return u
        for n in ns[:2]:   # tim kiem khi khong co trang trung ten
            d = get(f"https://{lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
                **base, "generator": "search", "gsrsearch": f"{n} {year} film" if lang == "en" else f"{n} {year}", "gsrlimit": 4}))
            time.sleep(1.5)
            if (u := _pick((d or {}).get("query", {}).get("pages", {}), year)):
                return u
    return None


def main():
    posters = json.loads(OUT.read_text())
    rows = list(csv.DictReader(gzip.open(ROOT / "seed" / "movies_ready.csv.gz", "rt", encoding="utf-8")))
    todo = sorted((r for r in rows if int(r["rating_count"]) >= 10 and not posters.get(r["movie_id"])), key=lambda r: -int(r["rating_count"]))
    print(len(todo), "phim thieu", flush=True)
    for n, r in enumerate(todo, 1):
        url = find(r["title"])
        if url:
            posters[r["movie_id"]] = url
            OUT.write_text(json.dumps(posters))
        print(n, "OK " if url else "-- ", r["title"][:60], flush=True)
    print("con thieu:", sum(1 for r in todo if not posters.get(r["movie_id"])))


main()
