# Doumar — bản demo có dịch vụ thật

Đã được người dùng duyệt triển khai cả giai đoạn 1–4 ngày 27/11/2026.

- Windows và Linux; demo trên một máy tại một thời điểm, Internet ổn định.
- Giữ Free/Plus/Pro, không cấp quyền trả phí giả để thay cho kiểm thử thanh toán.
- Khôi phục nút Thêm nhanh và chọn/lưu đề xuất AI, bao gồm xác nhận riêng bản sơ bộ.
- Giữ Python/Flet, SQLite desktop và API cục bộ. Không viết lại bằng Flutter/Dart.
- Gemini thật, Google OAuth, API đồng bộ thật, Calendar hai chiều, VNPAY Sandbox.
- Xung đột lịch ưu tiên chỉnh sửa mới nhất. Xóa lịch không xóa công việc liên quan; có dữ liệu khôi phục.
- Chỉ lịch chuyên dụng do app tạo thuộc phạm vi OAuth hiện tại; không sửa lịch cá nhân khác.
- Không công bố kết nối thật thành công trước khi có cấu hình và bằng chứng; không công bố Windows đạt từ kết quả Linux.

## Phương án
Giữ kiến trúc hiện tại được chọn để giảm rủi ro viết lại và giữ dữ liệu. VNPAY Sandbox được chọn vì có giao dịch test tách khỏi production; payOS hiện có trong code nhưng không có sandbox riêng.

## Điều kiện ngoài code
Người dùng đã có khóa Gemini, cần hướng dẫn tạo Google OAuth và merchant VNPAY Sandbox. Không thu thập bí mật qua chat. Một HTTPS tunnel cho API local cần thiết để nhận IPN thanh toán; chỉ chạy khi người dùng cấu hình.
