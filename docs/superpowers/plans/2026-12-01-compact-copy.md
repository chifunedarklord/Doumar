# Tinh gọn câu chữ toàn bộ app

Người dùng yêu cầu áp dụng toàn app và giữ thông tin cần thiết.

- [x] Bỏ phụ đề lặp ở Trang chủ, Chat AI, Báo cáo, màn hình gói.
- [x] Thu gọn mô tả Đồng bộ/Google/lịch/việc nhỏ/dữ liệu/nhắc việc; ẩn ghi chú kỹ thuật về kho khóa khi không có lỗi.
- [x] Chuyển hướng dẫn editor sang tooltip; giữ lỗi, trạng thái và dữ liệu người dùng.
- [x] Điều khoản giá, hạn mức và gia hạn được giữ trong mục mở rộng. Cách tính báo cáo cũng chuyển sang mục mở rộng.
- [x] Kiểm thử và kiểm tra ảnh cửa sổ thật; không sửa business logic, giá, quyền hay dữ liệu người dùng.

Xác minh: bộ 309 test có 308 đạt, lỗi có sẵn test_password_change_validation (user None). Native QA 49/49 kiểm tra chạy xong ở 1280×820 và 1040×600; đã xem ảnh các màn chính. Rà soát mã không phát hiện mất thông tin cần thiết hay hồi quy. Chỉ thay nội dung hiển thị và cách mở phần giải thích; dữ liệu người dùng, giá, quyền và luồng lưu/thanh toán không đổi.
