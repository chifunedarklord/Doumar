# Thông tin gói tài khoản và nhắc gia hạn

Yêu cầu đã duyệt: ẩn Nâng cấp cho gói trả phí đang hiệu lực, hiển thị tên/gói/hạn dùng trong Tài khoản, chuyển Gia hạn vào Tài khoản, nhắc khi còn <=7 ngày và không lặp cùng kỳ.

- [x] Helper tính gói hiệu lực từ Access verified và hạn UTC, định dạng theo timezone hồ sơ; không coi pending/unavailable là Free đã xác minh.
- [x] Panel thông tin người dùng và gói trong Tài khoản, Gia hạn/kiểm tra gói.
- [x] Sidebar cập nhật ngay khi server xác nhận thanh toán; kiểm tra lại định kỳ khi app mở để nhận hết hạn/gia hạn.
- [x] Thông báo trong app, dấu nhắc theo tài khoản+gói+ngày hết hạn trong Storage memory; đọc gói xác nhận trước khi nhắc.
- [x] Kiểm thử ranh giới 7 ngày/hết hạn, khôi phục/dedup, UI và ảnh chụp bằng dữ liệu tạm.

Xác minh: 5 test subscription + 5 test payment notice đạt; toàn bộ 309 test có 308 đạt, lỗi có sẵn test_password_change_validation (user None). Đã chụp app Flet thật với user/database tạm, kiểm tra profile và sidebar ẩn Nâng cấp tại reports/qa/subscription/account-pro.png. Dấu nhắc chỉ lưu theo kỳ, không cấp quyền và không ghi đè entitlement. Chưa kiểm tra thông báo hệ điều hành; thông báo tính năng là SnackBar trong app khi app mở.
