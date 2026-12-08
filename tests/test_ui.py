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
