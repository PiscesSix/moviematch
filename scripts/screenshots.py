"""Chup anh giao dien app dang chay (Playwright + Chromium he thong).

Dung: python scripts/screenshots.py [BASE_URL] [thu_muc_dich] [tien_to]
Mac dinh: http://127.0.0.1:8000, figures/screenshots, tien to rong.
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
base = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "figures" / "screenshots"
prefix = sys.argv[3] if len(sys.argv) > 3 else ""
out.mkdir(parents=True, exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1280, "height": 860})
    page.set_default_timeout(90_000)  # Render Free can spin up trong ~1 phut

    page.goto(base + "/")
    page.screenshot(path=out / f"{prefix}01_home.png")

    page.goto(base + "/?q=Toy+Story")
    page.wait_for_selector(".card")
    page.screenshot(path=out / f"{prefix}02_search.png")

    page.goto(base + "/recommendations/1")
    page.wait_for_selector(".rank")
    page.screenshot(path=out / f"{prefix}03_recommendations.png", full_page=True)

    page.goto(base + "/docs")
    page.wait_for_selector(".opblock")
    page.screenshot(path=out / f"{prefix}04_docs.png")

    page.goto(base + "/api/movies/1/similar?limit=3")
    page.screenshot(path=out / f"{prefix}05_api_json.png")
    browser.close()
print("saved to", out)
