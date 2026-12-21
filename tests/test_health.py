import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database import engine
from app.main import app

client = TestClient(app)


def _db_available() -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1 FROM movies LIMIT 1"))
        return True
    except Exception:
        return False


needs_db = pytest.mark.skipif(not _db_available(), reason="Khong ket noi duoc DB co du lieu")


def test_docs_available():
    response = client.get("/docs")
    assert response.status_code == 200


@needs_db
def test_unknown_movie_returns_404():
    response = client.get("/api/movies/999999999/similar")
    assert response.status_code == 404


@needs_db
def test_health_and_search():
    body = client.get("/health").json()
    assert body["status"] == "ok" and body["database"] == "connected"
    rows = client.get("/api/movies", params={"q": "Toy Story"}).json()
    assert rows and "Toy Story" in rows[0]["title"]


@needs_db
def test_similar_has_at_most_20_and_ordered():
    body = client.get("/api/movies/1/similar").json()
    ranks = [r["rank"] for r in body["recommendations"]]
    assert ranks == sorted(ranks) and len(ranks) <= 20


@needs_db
def test_ready_and_model_info():
    r = client.get("/ready")
    assert r.status_code == 200 and r.json()["ready"] is True
    info = client.get("/model/info").json()
    assert info["service"] == "da4-moviematch" and info["runs_at_runtime"] is False
    assert info["data"]["movies_with_recommendations"] > 0
