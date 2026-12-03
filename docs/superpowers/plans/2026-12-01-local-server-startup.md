# Tự khởi động API cùng app

Mục tiêu đã được người dùng duyệt: chạy app tự bật API cho Google và VNPay; dùng lại API đang chạy; chỉ dừng tiến trình do app tạo.

Kiến trúc: Python subprocess chạy `-m server.app`, kiểm tra `/health` trước khi mở Flet, giữ khóa thanh toán/OAuth trong cấu hình server. API từ xa không sinh tiến trình local. Tunnel HTTPS hiện có được quản lý riêng.

- [x] Viết kiểm thử cho API từ xa, dùng lại API, khởi động/chờ sẵn sàng, lỗi/timeout và dọn tiến trình.
- [x] Thêm `core/local_server.py` với context manager `local_api()`; tách nhật ký vào `server-data/api-startup.log`, không in biến môi trường.
- [x] Bọc lối chạy giao diện trong main.py; giữ chế độ background độc lập.
- [x] Cập nhật hướng dẫn; chạy kiểm thử tập trung và bộ kiểm thử hiện có. Báo riêng lỗi ngoài phạm vi.

Ràng buộc: không tự mở tunnel, không sửa khóa, không chuyển API từ xa về local, không dừng server có sẵn; lỗi server phải có thông báo cùng đường dẫn log.

Kết quả: 10 kiểm thử vòng đời đạt; kiểm tra tiến trình API thật/database tạm đạt (khởi động, dùng lại, dừng). Bộ kiểm thử 270 ca: 269 đạt, lỗi có sẵn test_password_change_validation (user None). Không chạy thanh toán hoặc đăng nhập Google thật.
