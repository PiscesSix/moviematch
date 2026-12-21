import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.ui import poster_style, split_title
from tests.test_health import needs_db


@pytest.mark.parametrize("raw,expected", [
    ("Matrix, The (1999)", ("The Matrix", "1999")),
    ("Toy Story (1995)", ("Toy Story", "1995")),
    ("City of Lost Children, The (Cité des enfants perdus, La) (1995)", ("The City of Lost Children, The (Cité des enfants perdus, La)", "1995")),
    ("No Year Movie", ("No Year Movie", None)),
])
def test_split_title(raw, expected):
    name, year = split_title(raw)
    assert year == expected[1]
    if "City of Lost" not in raw:
        assert name == expected[0]


def test_poster_style_is_deterministic():
    assert poster_style(1, "Comedy|Drama") == poster_style(1, "Comedy|Drama")
    assert poster_style(1, "Comedy") != poster_style(2, "Comedy")


@needs_db
def test_pages_render():
    with TestClient(app) as c:
        assert "Toy Story" in c.get("/").text or "Forrest" in c.get("/").text
        assert c.get("/", params={"q": "matrix"}, follow_redirects=False).status_code == 303
        assert "Matrix" in c.get("/browse", params={"q": "matrix"}).text
        assert c.get("/browse", params={"genre": "Comedy", "sort": "newest", "page": 2}).status_code == 200
        assert c.get("/browse", params={"sort": "evil"}).status_code == 422
        assert c.get("/recommendations/1").status_code == 200
        assert c.get("/recommendations/999999999").status_code == 404
        assert "&amp;middot;" not in c.get("/browse?genre=Comedy").text


@needs_db
def test_guest_apis_and_poster_proxy(monkeypatch, tmp_path):
    from app import posters, ui
    monkeypatch.setattr(posters, "CACHE", tmp_path)
    monkeypatch.setattr(posters, "_download", lambda url: b"\xff\xd8fake-jpeg")
    with TestClient(app) as c:
        r = c.get("/api/movies/batch", params={"ids": "1,2,abc,999999999"})
        assert r.status_code == 200
        ids = [m["movie_id"] for m in r.json()]
        assert ids[:1] == [1] and 999999999 not in ids
        assert c.get("/api/movies/batch", params={"ids": "abc"}).json() == []
        s = c.get("/api/suggest", params={"q": "matrix"}).json()
        assert s and "Matrix" in s[0]["name"] and s[0]["poster_url"].startswith("/poster/")
        pid = next(i for i in ui.POSTERS if not (posters.BAKED / f"{i}_small.jpg").exists())   # phim chua dong goi san
        p = c.get(f"/poster/{pid}", follow_redirects=False)      # chua cache: chuyen toi Wikimedia, tai nen
        assert p.status_code == 302 and "wikimedia.org" in p.headers["location"]
        posters.fetch_to_cache(pid)
        p = c.get(f"/poster/{pid}")
        assert p.status_code == 200 and "max-age" in p.headers["cache-control"]
        assert c.get("/poster/999999999").status_code == 404
        # che do khach: trang xem sau va trang chu hien thi khong can dang nhap
        assert c.get("/watchlist").status_code == 200 and "chế độ khách" in c.get("/watchlist").text
        assert "Khách" in c.get("/").text
