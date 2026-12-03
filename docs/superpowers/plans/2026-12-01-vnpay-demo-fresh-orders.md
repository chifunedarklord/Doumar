# VNPay Sandbox: mỗi lần bấm thanh toán tạo đơn mới

Yêu cầu đã duyệt: không mở lại link hết hạn, mỗi thao tác thanh toán demo tạo mã yêu cầu và đơn mới.

- [x] UI tạo UUID mới mỗi lần bấm VNPay, khóa thao tác trong lúc tạo đơn; tự mở link vừa tạo.
- [x] API cho phép nhiều đơn VNPay Sandbox đang chờ; giữ idempotency cùng request_id và quy tắc ưu đãi hiện tại.
- [x] Giữ nguyên guard Visa/QR, lịch sử đơn cũ và đường kiểm tra riêng cho đơn cũ.
- [x] Giữ quyền Pro khi đơn Plus Sandbox cũ được xác nhận sau đó; vẫn ghi nhận đơn đã thanh toán.
- [x] Kiểm thử và cập nhật docs/DEMO.md.

Xác minh: 273 kiểm thử chạy, 272 đạt; lỗi có sẵn test_password_change_validation (user None). Kiểm thử mới chứng minh request_id/link khác nhau, API tạo hai đơn độc lập, lịch sử kiểm tra đúng đơn cũ, thanh toán Plus cũ không hạ Pro. Kiểm tra cú pháp đạt. Không gọi thanh toán VNPay thật, không sửa dữ liệu hoặc cấu hình tài khoản hiện có.
