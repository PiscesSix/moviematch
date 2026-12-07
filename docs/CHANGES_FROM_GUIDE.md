# Cac dieu chinh so voi tai lieu huong dan (da4.pdf)

| # | Noi dung trong PDF | Van de | Cach sua |
|---|---|---|---|
| 1 | `app/models.py`: `from sqlalchemy import ... Real ...` | `ImportError`: SQLAlchemy chi co `REAL` (viet hoa) | Doi thanh `REAL` |
| 2 | `build_similarity_table`: dem `common` bang `observed[i].multiply(observed[j]).sum()` trong vong lap ~N x 60 lan | Cham: moi lan la mot phep nhan ma tran thua | Tinh truoc `co = observed @ observed.T`, moi phim nguon lay mot dong `co[i]` roi tra theo chi so lang gieng. Test `tests/test_pipeline.py::test_cooccurrence_matches_legacy_counting` so sanh voi cach cu (giu lai trong `build_similarity_table_legacy`) tren tap con, ket qua giong het |
| 3 | `observed` dung `int16` | An toan voi ban Small (610 user) nhung khong an toan khi nhan ma tran (tran so) | Doi sang `int32` |
| 4 | Cong thuc adjusted cosine "mau so tren toan bo user" | Khac adjusted cosine goc cua Sarwar et al. (2001), von chi tong tren tap nguoi danh gia chung. Voi gia tri thieu = 0, tich vo huong chi cong tu cac user danh gia ca hai phim, nhung chuan (mau so) tinh tren moi user danh gia phim do | Giu nguyen cong thuc cua PDF (theo yeu cau), noi ro trong bao cao (muc co so ly thuyet va thuc nghiem) |
| 5 | `row_to_dict` trong `app/main.py` | Ham khong duoc dung (code chet) | Xoa |
| 6 | `tests/test_health.py::test_unknown_movie_returns_404` | Can ket noi DB, test fail khi khong co DB | `pytest.mark.skipif` khi khong ket noi duoc DB; them `requirements-dev.txt` (`pytest`, `httpx`, ...); them test cho search/health/similar |
| 7 | "Toi da khoang 180.000 quan he goi y" (muc 15.2) | Con so khong dung voi ban Small: chi 2.269 phim du 10 rating, moi phim toi da 20 dong => toi da 45.380 dong; thuc te 45.324 dong | Ghi so thuc te vao `results/pipeline_stats.json` va bao cao; DB thuc te ~13 MB |
| 8 | `.python-version` = 3.12.8 | May phat trien dung Python 3.12.13 (uv). Cac phien ban pin trong PDF cai duoc khong can nang cap | Giu nguyen pin cua PDF; `.python-version` giu 3.12.8 cho Render |
| 9 | CSS `.card h3` | Nhan `#rank` (position: absolute) de len tieu de dai | Them `padding-right: 36px` cho `.card h3` |
| 10 | `scripts/build_recommendations.py` hard-code tham so | Kho tai su dung cho danh gia / ablation | Dua tham so vao `Params` (gia tri mac dinh = PDF), `python scripts/build_recommendations.py` van ra dung 2 CSV nhu PDF |

## Han che con lai (khong sua vi nam ngoai pham vi PDF)

- Tim kiem `LOWER(title) LIKE '%q%'` khong dung duoc index (dau `%` o dau mau), nhung bang chi ~9.7k dong nen van nhanh.
- Ky tu `%` va `_` nguoi dung nhap duoc coi la ky tu dai dien cua `LIKE`.
- `similarities_ready.csv` chi chua phim co >= 10 rating; phim con lai khong co goi y (giao dien hien thong bao thieu du lieu).
