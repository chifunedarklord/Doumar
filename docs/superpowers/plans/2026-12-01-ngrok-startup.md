# Tự bật ngrok cùng app

Người dùng đã duyệt việc công khai API local qua đúng URL ngrok hiện có.

Kiến trúc: sau local_api(), context manager local_tunnel() đọc TASKFLOW_PUBLIC_URL từ server/.env (biến môi trường ưu tiên), chỉ chạy với API loopback và URL ngrok HTTPS. Dùng CLI ngrok hiện có, token trong config ngrok hoặc NGROK_AUTHTOKEN; không chuyển bí mật server khác vào cấu hình ngrok. Không tự thay URL thanh toán.

- [x] Test trước: bỏ qua API remote/URL không ngrok, dùng lại đúng tunnel và upstream, tạo tiến trình, lỗi/timeout/cleanup.
- [x] Thêm core/local_tunnel.py; chờ đúng tunnel inspector và public health trước khi mở Flet; log riêng, chỉ dừng tiến trình được tạo.
- [x] Bọc startup main.py sau local_api; background không bị ảnh hưởng.
- [x] Hướng dẫn, kiểm thử, rà soát và thử tunnel thật nếu môi trường cho phép.

Giới hạn: tunnel có sẵn nhưng trỏ upstream khác phải báo lỗi; không tắt hoặc sửa tunnel do người dùng chạy. Không tạo giao dịch hay đăng nhập Google thật trong xác minh.

Kết quả: 10/10 test ngrok đạt, kiểm tra mã không có finding. Ngrok thật đã mở đúng domain, public /health đạt và dọn owned process sau thử. Do Snap launcher không chạy trong sandbox/capability của công cụ, kiểm tra live dùng cùng binary ngrok bên trong Snap kèm đúng file cấu hình Snap; app vẫn dùng lệnh ngrok trong PATH của người dùng. Chưa thử Windows. Bộ 283 test: 282 đạt, lỗi có sẵn test_password_change_validation (user None).
