# Hộp thoại thanh toán thành công

Yêu cầu: sau thanh toán hiển thị bảng thông báo thành công trong app.

- [x] Thêm AlertDialog dựa trên order_status=paid từ server; số tiền, mã đơn, thông tin gói và Đóng; không tin URL browser return.
- [x] Với đơn VNPay mới, tự kiểm tra mỗi 5 giây tối đa 15 phút; chống gọi chồng bằng busy; hủy task khi đổi đơn/rời màn hình.
- [x] Mỗi đơn thông báo một lần, tiếp tục hỗ trợ Kiểm tra thanh toán và đơn lịch sử.
- [x] Kiểm thử: 4 test mới đạt; bộ 287 test có 286 đạt, lỗi có sẵn test_password_change_validation (user None). Rà soát không có finding. Chưa xác minh cửa sổ Flet thật hay thực hiện thanh toán trực tiếp.
