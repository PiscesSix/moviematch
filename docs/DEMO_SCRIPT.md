# Kịch bản demo 3 phút — MovieMatch

## Chuẩn bị (trước giờ demo 2–3 phút) — cold start
1. Mở `https://moviematch-api-fqmq.onrender.com/health`, đợi `{"status":"ok","database":"connected",...}` (service free ngủ sau 15 phút, khởi động lại ~1 phút).
2. Mở trang chủ, tìm thử một phim để chắc DB đã nóng.
3. Mở sẵn tab `/docs` và ảnh dự phòng `figures/screenshots/prod_da4_detail.png`.
4. Free Postgres hết hạn sau 30 ngày: nếu DB trống, service tự nạp `seed/*.csv.gz` khi khởi động.

## Kịch bản
| Thời gian | Làm gì | Nói gì |
|---|---|---|
| 0:00–0:20 | Trang chủ | "MovieMatch gợi ý phim tương tự từ MovieLens Latest Small, dùng item-item collaborative filtering." |
| 0:20–1:00 | Gõ `Toy Story`, chọn phim | "Mỗi phim có tối đa 20 gợi ý, kèm độ tương đồng, số người đánh giá chung và điểm trung bình. Toy Story 2 đứng đầu với 81 người chung." |
| 1:00–1:30 | Duyệt theo thể loại, sắp xếp, mở bản mobile | "Giao diện có duyệt, lọc, phân trang và responsive." |
| 1:30–2:00 | `/docs`, gọi `/api/movies/1/similar` | "Cùng dữ liệu có sẵn dạng REST API JSON, tự sinh tài liệu Swagger." |
| 2:00–2:30 | Slide kiến trúc | "Cosine tính offline; Render chỉ đọc 2 bảng PostgreSQL 13 MB nên chạy được trên gói Free, một worker." |
| 2:30–3:00 | Slide đánh giá | "Hit rate@10 đạt 41,7%, cao hơn Popularity 31,9%; cosine thô nhỉnh hơn nhưng độ phủ thấp hơn. Hạn chế: chưa cá nhân hóa." |

## Nếu có sự cố
- Trang chậm: service vừa spin up, đợi `/health` rồi thử lại, không refresh liên tục.
- Mất mạng: dùng ảnh trong `figures/screenshots/` (`prod_da4_*.png`).
- Phim không có gợi ý: phim dưới 10 rating, giao diện báo thiếu dữ liệu — đây là hành vi thiết kế.
