# Tách cài đặt và trạng thái Google Calendar

Yêu cầu người dùng: sau khi liên kết, hiện tài khoản/trạng thái và tự đồng bộ, ẩn liên kết/kiểm tra thủ công; ngắt kết nối vẫn có. Cài đặt chỉ chứa tùy chọn ứng dụng, Tài khoản chứa hồ sơ, lịch Google, đồng bộ và bảo mật.

1. TDD trạng thái panel và hai màn hình; tách builder, sửa router/đường quay lại hồ sơ.
2. TDD email Google lấy từ chính token Calendar; liên kết cũ xác nhận thêm email bằng OAuth, giữ lịch cũ, không giả định email đăng nhập.
3. Nhúng calendar worker vào API demo, status phản ánh worker thật; tự tải trạng thái panel khi mở và polling có hủy khi rời trang.
4. Chạy QA, lint, compile, render screenshots; khởi động lại tiến trình demo khi không đang nhập form OAuth.

Giữ kiến trúc và dữ liệu hiện có; không ngắt liên kết hoặc thay lịch đang dùng tự động. Không in tokens/secrets.
