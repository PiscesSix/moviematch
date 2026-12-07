"""Luu vi du request/response that cua API (TestClient, can DB co du lieu) cho bao cao."""
import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.main import app  # noqa: E402

OUT = ROOT / "report" / "generated"
OUT.mkdir(parents=True, exist_ok=True)
c = TestClient(app)
search = c.get("/api/movies", params={"q": "Toy Story", "limit": 2}).json()
similar = c.get("/api/movies/1/similar", params={"limit": 2}).json()
health = c.get("/health").json()
notfound = c.get("/api/movies/999999999/similar")
for name, obj in (("api_search", search), ("api_similar", similar), ("api_health", health),
                  ("api_404", {"status_code": notfound.status_code, **notfound.json()})):
    (OUT / f"{name}.json").write_text(json.dumps(obj, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
print("saved", [p.name for p in OUT.glob("api_*.json")])
