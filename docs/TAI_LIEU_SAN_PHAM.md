# Tài liệu sản phẩm — MovieMatch

Bản đầy đủ có công thức, bảng và hình nằm trong báo cáo LaTeX `report/` (biên dịch trên Overleaf, xem `report/README_OVERLEAF.md`). Tài liệu này là bản tóm tắt dùng nộp kèm sản phẩm.

## 1. Bài toán
Người dùng tìm một phim và nhận tối đa 20 phim tương tự, kèm điểm tương đồng, thể loại, số lượt đánh giá và điểm trung bình. Có giao diện HTML và REST API (`/docs`). Phạm vi cố ý nhỏ: không Redis, Celery, FAISS, pgvector hay frontend riêng.

## 2. Dữ liệu
MovieLens Latest Small (GroupLens): 100 836 rating, 610 người dùng, 9 742 phim. Sau khi giữ phim có ít nhất 10 rating còn 2 269 phim; ma trận item–user có 81 116 ô khác 0 (mật độ 5,9%).

## 3. Thuật toán
- **Adjusted cosine:** r'(u,i) = r(u,i) − mean(u); s(i,j) = Σ r'(u,i)·r'(u,j) / (‖r'(·,i)‖·‖r'(·,j)‖).
- **Significance weighting:** s_final = s · min(n_ij / 10, 1), với n_ij là số người cùng đánh giá hai phim.
- **Tham số:** MIN_RATINGS_PER_MOVIE=10, MIN_COMMON_RATERS=3, SIGNIFICANCE_THRESHOLD=10, CANDIDATE_K=60, FINAL_K=20.
- Kết quả: 45 324 dòng gợi ý cho 2 269 phim. Pipeline chạy khoảng 1 giây.

## 4. Kiến trúc
```
OFFLINE: MovieLens CSV → pandas → ma trận thưa SciPy → NearestNeighbors
         → movies_ready.csv + similarities_ready.csv
              │  PostgreSQL COPY (hoặc tự nạp seed/ lúc khởi động)
RUNTIME (Render Free): PostgreSQL (movies, movie_similarities, ~13 MB)
         → FastAPI + SQLAlchemy + Jinja2, 1 worker → Trình duyệt / JSON
```
Runtime chỉ cài `requirements.txt` (không có pandas, SciPy, scikit-learn). Phần bổ sung ngoài hướng dẫn: poster, duyệt/lọc/sắp xếp, danh sách xem sau, đăng nhập chung qua Hub Auth.

## 5. API
| Endpoint | Chức năng |
|---|---|
| `/` | Giao diện tìm phim |
| `/docs` | Swagger UI |
| `/api/movies?q=Toy` | Tìm phim theo tiêu đề |
| `/api/movies/{id}/similar` | Phim tương tự (404 nếu không có phim) |
| `/health` | Kiểm tra DB (`status`, `database`) |

## 6. Đánh giá
Chia rating theo thời gian (80% đầu train, 20% sau test), 576 người dùng, ngưỡng thích ≥ 4 sao (`results/eval_main.csv`). Ở k = 10:

| Phương pháp | Hit rate | NDCG | Coverage |
|---|---|---|---|
| Ngẫu nhiên | 0,066 | 0,008 | 0,950 |
| Popularity | 0,319 | 0,078 | 0,053 |
| Adjusted cosine, không SW | 0,384 | 0,085 | 0,432 |
| **Adjusted cosine + SW (theo hướng dẫn)** | **0,417** | **0,097** | **0,329** |
| Item-kNN cosine thô | 0,464 | 0,115 | 0,301 |

Cosine thô cho độ chính xác cao hơn một chút trên tập này; phương pháp theo hướng dẫn vẫn vượt Popularity và baseline ngẫu nhiên. Ablation tham số: `results/eval_ablation.csv`. Kiểm tra định tính 10 phim: `results/qualitative*.csv` (phim ít dữ liệu như Titanic cho kết quả kém ổn định).

## 7. Kiểm thử
14 test pass (`pytest`): health, tìm kiếm, similar, pipeline (đối chiếu cách đếm đồng xuất hiện), giao diện, danh sách xem sau. Các điều chỉnh so với PDF hướng dẫn: `docs/CHANGES_FROM_GUIDE.md`.

## 8. Triển khai
Render Blueprint (`render.yaml`): một Web Service Free + PostgreSQL Free. URL: https://moviematch-api-fqmq.onrender.com. Lần đầu dịch vụ tự nạp `seed/*.csv.gz` khi bảng `movies` trống. Hạn chế vận hành: cold start khoảng 1 phút; Free Postgres hết hạn sau 30 ngày (tạo lại DB và chạy lại bước nạp).

## 9. Hạn chế và hướng phát triển
- Chưa cá nhân hóa theo người dùng; phim dưới 10 rating không có gợi ý.
- Adjusted cosine không dùng nội dung (thể loại, diễn viên).
- Hướng phát triển: chọn 3–5 phim yêu thích rồi cộng điểm có trọng số; fallback theo thể loại cho phim cold-start; `pg_trgm` cho tìm kiếm sai chính tả.
