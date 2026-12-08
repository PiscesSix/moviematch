"""Danh sach xem sau voi token RS256 that do mot 'Hub Auth' gia lap ky (khong can mang)."""
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import watchlist
from app.database import engine
from app.hub_auth_client import HubVerifier
from app.main import app
from tests.test_health import needs_db


@pytest.fixture()
def hub(monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    v = HubVerifier("http://hub/jwks", "http://hub")
    v._keys = {"k1": key.public_key()}
    v._fetched = time.time()
    monkeypatch.setattr(watchlist, "verifier", v)

    def token(sub="u-test", exp=3600, iss="http://hub"):
        now = int(time.time())
        return jwt.encode({"iss": iss, "sub": sub, "username": "t", "iat": now, "exp": now + exp}, key,
                          algorithm="RS256", headers={"kid": "k1"})
    return token


def test_requires_valid_token(hub):
    c = TestClient(app)
    assert c.get("/api/me").status_code == 401
    assert c.get("/api/me", headers={"Authorization": "Bearer xxx"}).status_code == 401
    assert c.get("/api/me", headers={"Authorization": f"Bearer {hub(exp=-10)}"}).status_code == 401
    assert c.get("/api/me", headers={"Authorization": f"Bearer {hub(iss='http://evil')}"}).status_code == 401
    ok = c.get("/api/me", headers={"Authorization": f"Bearer {hub()}"})
    assert ok.status_code == 200 and ok.json()["sub"] == "u-test"


@needs_db
def test_watchlist_roundtrip(hub):
    with TestClient(app) as c:  # lifespan tao bang watchlist
        h = {"Authorization": f"Bearer {hub(sub='u-roundtrip')}"}
        assert c.put("/api/watchlist/1", headers=h).status_code == 204
        assert c.put("/api/watchlist/1", headers=h).status_code == 204  # idempotent
        assert c.put("/api/watchlist/999999999", headers=h).status_code == 404
        items = c.get("/api/watchlist", headers=h).json()
        assert items["count"] == 1 and items["items"][0]["movie_id"] == 1
        other = {"Authorization": f"Bearer {hub(sub='u-other')}"}
        assert c.get("/api/watchlist", headers=other).json()["count"] == 0  # tach theo nguoi dung
        assert c.delete("/api/watchlist/1", headers=h).status_code == 204
        assert c.get("/api/watchlist", headers=h).json()["count"] == 0
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM watchlist WHERE user_sub LIKE 'u-%'"))
