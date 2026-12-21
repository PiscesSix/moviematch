# Nội dung slide Canva — DA4 MovieMatch (9 slide)

Màu: nền trắng, tím nhấn `#5b4bdb`, chữ `#18202a`. Font Inter / Be Vietnam Pro. Ảnh nằm trong `figures/screenshots/` và `figures/`.

---

## Slide 1 — MovieMatch: hệ thống gợi ý phim
- Dự án 4: item-item collaborative filtering
- MovieLens Latest Small · FastAPI · PostgreSQL · Render
- Nhóm: [tên nhóm / thành viên] · Giảng viên: [tên]

**Hình:** `figures/screenshots/prod_da4_home.png`
**Ghi chú:** Em xin trình bày MovieMatch, web gợi ý phim tương tự, đã triển khai trực tuyến trên Render.

---

## Slide 2 — Bài toán và mục tiêu
- Tìm phim, nhận tối đa 20 phim tương tự
- Hiển thị độ tương đồng, thể loại, điểm TB
- Giao diện HTML và REST API (`/docs`)
- Chạy được trên Render Free (512 MB RAM)

**Hình:** `figures/screenshots/03_recommendations.png`
**Ghi chú:** Phạm vi cố ý nhỏ: không đăng nhập bắt buộc để gợi ý, không Redis hay worker, để dễ kiểm thử và vừa tài nguyên miễn phí.

---

## Slide 3 — Dữ liệu MovieLens Latest Small
- 100 836 rating, 610 người dùng, 9 742 phim
- Giữ phim có ≥ 10 rating: còn 2 269 phim
- Ma trận item–user thưa, mật độ 5,9%
- Long-tail: ít phim có rất nhiều rating

**Hình:** `figures/eda_movie_longtail.pdf` (xuất PNG) hoặc `figures/eda_rating_dist.pdf`
**Ghi chú:** Phim ít rating không đủ tin cậy nên bị loại khỏi bảng gợi ý; giao diện báo thiếu dữ liệu cho các phim đó.

---

## Slide 4 — Thuật toán
- Adjusted cosine: trừ trung bình rating mỗi người dùng
- Significance weighting: nhân min(n/10, 1)
- Tối thiểu 3 người đánh giá chung
- 60 láng giềng ứng viên, lưu 20 phim tốt nhất

**Hình:** công thức s(i,j) (tự vẽ) và bảng 5 tham số
**Ghi chú:** Trừ trung bình giảm ảnh hưởng người dễ tính hay khắt khe. Trọng số tin cậy làm giảm điểm cặp phim chỉ có vài người chung.

---

## Slide 5 — Kiến trúc: tính ngoại tuyến, phục vụ nhẹ
- Offline: pandas + SciPy + scikit-learn tạo 2 file CSV
- PostgreSQL chỉ có 2 bảng: movies, movie_similarities (13 MB)
- Runtime: FastAPI + SQLAlchemy + Jinja2, 1 worker
- Không cài pandas/scikit-learn trên Render

**Hình:** sơ đồ OFFLINE → PostgreSQL → FastAPI → Trình duyệt (tự vẽ)
**Ghi chú:** Toàn bộ tính cosine làm trước, nên mỗi request chỉ là một truy vấn SQL; pipeline chạy chưa tới 1 giây.

---

## Slide 6 — Đánh giá
- Chia theo thời gian: 80% rating đầu train, 20% sau test
- 576 người dùng đánh giá, k = 5/10/20
- Hit rate@10: 41,7% (ngẫu nhiên 6,5%)
- Hơn Popularity (31,9%); cosine thô nhỉnh hơn (46,4%)

**Hình:** `figures/eval_main_bars.pdf` (xuất PNG)
**Ghi chú:** Adjusted cosine kèm trọng số cho độ phủ danh mục cao hơn Popularity rất nhiều, nhưng cosine thô nhỉnh hơn về độ chính xác. Em nêu rõ điều này trong báo cáo.

---

## Slide 7 — Ablation và kiểm tra định tính
- Tăng ngưỡng significance: chính xác tăng, độ phủ giảm
- Top 10 của Toy Story: Toy Story 2, Aladdin, …
- Phim ít dữ liệu (Titanic) cho kết quả kém ổn định
- Sequel/remake chiếm vị trí cao ở phim series

**Hình:** `figures/eval_ablation.pdf` (xuất PNG) + `figures/screenshots/prod_da4_detail.png`
**Ghi chú:** Có đánh đổi giữa chính xác và độ đa dạng. Giá trị mặc định lấy theo tài liệu hướng dẫn.

---

## Slide 8 — Giao diện, nền tảng và demo
- Duyệt, lọc thể loại, sắp xếp, phân trang, poster
- Chế độ khách (không cần đăng nhập), xem sau, SSO tùy chọn
- Responsive, có bản mobile
- Demo: tìm "Toy Story" → xem 20 gợi ý

**Hình:** `figures/screenshots/ui2_home.png`, `ui2_browse.png`, `ui2_mobile.png`, `prod_hub_arch.png`
**Ghi chú:** Ngoài yêu cầu gốc, nhóm thêm xem sau và đăng nhập chung cho hệ sinh thái nhiều dự án.

---

## Slide 9 — Kết luận và hướng phát triển
- 14 test pass, deploy Render Free: `moviematch-api-fqmq.onrender.com`
- Hạn chế: chưa cá nhân hóa, phim ít rating thiếu gợi ý
- Free Postgres hết hạn sau 30 ngày; dữ liệu tái tạo bằng script
- Tiếp theo: chọn 3–5 phim yêu thích, fallback theo thể loại, pg_trgm

**Hình:** `figures/screenshots/prod_da4_home.png`
**Ghi chú:** Hệ thống đạt mục tiêu gợi ý nhẹ, chạy ổn trên tài nguyên miễn phí. Em xin cảm ơn thầy cô đã lắng nghe.
