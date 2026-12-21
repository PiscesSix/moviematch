"""Tai san poster cua N phim pho bien nhat vao seed/posters/ (commit vao Git) de lan mo dau tren Render khong phai cho Wikimedia.
Chay tuan tu, nghi giua cac yeu cau (Wikimedia gioi han toc do). Chay lai se bo qua file da co.
Dung: python scripts/bake_posters.py [N=400]
"""
import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import posters, ui  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 400
OUT = ROOT / "seed" / "posters"
OUT.mkdir(parents=True, exist_ok=True)
rows = sorted(csv.DictReader(open(ROOT / "seed" / "movies_ready.csv.gz".replace(".gz", ""), encoding="utf-8")) if (ROOT / "seed" / "movies_ready.csv").exists() else [],
              key=lambda r: -int(r["rating_count"]))
if not rows:
    import gzip
    rows = sorted(csv.DictReader(gzip.open(ROOT / "seed" / "movies_ready.csv.gz", "rt", encoding="utf-8")), key=lambda r: -int(r["rating_count"]))
ids = [int(r["movie_id"]) for r in rows if int(r["movie_id"]) in ui.POSTERS][:N]
ok = 0
for n, mid in enumerate(ids, 1):
    for size in (("small", "big") if n <= 8 else ("small",)):
        dst = OUT / f"{mid}_{size}.jpg"
        if dst.exists():
            continue
        f = posters.fetch_to_cache(mid, size)
        if f:
            dst.write_bytes(f.read_bytes())
            ok += 1
        time.sleep(1.0)
    if n % 20 == 0:
        print(n, "/", len(ids), "moi tai", ok, flush=True)
print("xong", ok)
