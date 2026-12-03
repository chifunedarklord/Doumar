# Trạng thái bản demo Doumar — 27/11/2026

## Đã làm và kiểm chứng cục bộ

- Khôi phục Thêm nhanh và chọn/lưu đề xuất AI; bản sơ bộ yêu cầu xác nhận riêng.
- Giữ các gói Free/Plus/Pro; thêm phương thức VNPAY Sandbox, chữ ký checkout/IPN/QueryDR, đối chiếu merchant/đơn/tiền, không cấp gói qua trang return, không cộng gói lặp.
- Calendar ưu tiên timestamp mới nhất, có bản khôi phục và dấu xóa; xóa lịch giữ task và hạn task, không tạo lại lịch vừa xóa. Hạn chót mới không tự trở thành giờ thực hiện trên Google.
- Lưu timestamp block có múi giờ, migration thêm cột không xóa dữ liệu; snapshot cũ chưa có timestamp vẫn nhận được.
- Bộ tạo cấu hình không ghi đè file, khóa mã hóa OAuth riêng; công cụ kiểm tra không in bí mật; launcher chung Windows/Linux.
- 228/228 kiểm thử tự động; 43/43 render native Linux, gồm AI draft/ready và checkout Sandbox; đã xem ảnh cửa sổ nhỏ của các phần mới.
- HTTP loopback thực: health, đăng ký, đăng nhập, tài khoản, đồng bộ đạt với SQLite tạm.
- compileall, git diff --check, pip check và Ruff (E9,F63,F7,F82) đạt.

## Còn cần để hoàn thành demo thật

- Nhập Gemini key vào server/.env và chạy một yêu cầu thật.
- Người dùng tạo Google OAuth/consent, thêm test user, bật Calendar API; chạy đăng nhập/cấp quyền và đồng bộ thật.
- Người dùng đăng ký merchant VNPAY Sandbox, điền key, cấu hình HTTPS tunnel/IPN; chạy thanh toán thử thực tế và xác nhận quyền gói.
- Chạy QA và kịch bản thiết bị trên Windows; workflow GitHub hiện chỉ là file chuẩn bị, chưa chạy.
- OCR cần Tesseract executable. Kiểm chứng micro/loa/thông báo nền/sleep-resume với hệ điều hành thật.
- Lịch Google lặp lại/cả ngày nhiều ngày chưa được nhập. Khôi phục lịch hiện qua dữ liệu backup, chưa có màn hình riêng.
- Chưa đóng gói bộ cài độc lập hoặc ký phát hành. Bản chạy hiện tại qua Python/venv.

Hướng dẫn từng bước và kịch bản: [DEMO.md](DEMO.md). Bằng chứng chi tiết nằm cục bộ trong reports/qa/DEMO_QA_2026-11-27.md, không đưa lên GitHub.

Không đánh dấu cả 4 giai đoạn hoàn tất khi các bước dịch vụ thật và Windows còn chưa chạy.

Gói mã nguồn demo: dist/Doumar-demo-source.zip; không chứa .env, database hay báo cáo/ảnh QA cục bộ. Cần cài Python và thư viện theo DEMO.md.

Cập nhật cuối ngày: Gemini đã gọi thật PASS; người dùng xác nhận đăng nhập Google được; API demo và heartbeat worker đang hoạt động, đồng bộ Calendar hiện có thành công. Chưa kiểm chứng chỉnh/sửa/xóa hai chiều với thao tác người dùng. Cài đặt và Tài khoản đã tách riêng; liên kết cũ cần cấp thêm quyền để hiển thị email đúng.
