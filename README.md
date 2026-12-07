# MovieMatch

He thong goi y phim su dung MovieLens Latest Small, item-item adjusted
cosine, FastAPI va PostgreSQL.

## Chay local
1. Tao virtual environment (`uv venv --python 3.12` hoac `python -m venv .venv`).
2. `pip install -r requirements-dev.txt` (hoac `requirements-train.txt` neu chi can pipeline).
3. Tai `ml-latest-small` vao `data/` (https://grouplens.org/datasets/movielens/latest/).
4. `python scripts/build_recommendations.py`
5. Khai bao `DATABASE_URL` (xem `.env.example`).
6. `python scripts/load_to_postgres.py`
7. `uvicorn app.main:app --reload`

## Endpoint
- `/`: giao dien tim phim
- `/docs`: Swagger UI
- `/api/movies?q=Toy`: tim phim
- `/api/movies/1/similar`: phim tuong tu
- `/health`: health check

## Danh gia, bao cao
- `python scripts/eda.py` — thong ke du lieu, hinh trong `figures/`
- `python scripts/evaluate.py` — danh gia top-N chia theo thoi gian + ablation (`results/*.csv`)
- `python scripts/collect_env.py` — thong tin moi truong, dung luong DB
- `python scripts/screenshots.py [BASE_URL] [thu_muc] [tien_to]` — chup anh giao dien (Playwright + Chromium)
- `python scripts/export_tables.py` — chuyen `results/` thanh bang/macro LaTeX trong `report/generated/`
- `report/` — bao cao LaTeX (bien dich tren Overleaf, xem `report/README_OVERLEAF.md`)
- `docs/CHANGES_FROM_GUIDE.md` — cac sua doi so voi tai lieu huong dan

## Deploy
Render Blueprint su dung `render.yaml`. Pipeline training chay offline;
Render runtime chi cai `requirements.txt`. Sau khi Blueprint tao DB, chay
`DATABASE_URL='<External Database URL>' python scripts/load_to_postgres.py`.
