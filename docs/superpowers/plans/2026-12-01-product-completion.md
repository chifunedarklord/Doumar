# Kế hoạch hoàn thiện TaskFlow

**Mục tiêu:** hoàn thiện các chức năng và UI đã duyệt mà giữ tương thích dữ liệu.
**Thiết kế:** ../specs/2026-12-01-product-completion-design.md
**Công nghệ:** Python/Flet, SQLAlchemy, SQLite desktop và backend hiện có.

## 1. Công việc và thao tác
- [x] Chốt giai đoạn 1 với người dùng.
- [x] Test tên gọi/cách mở dữ liệu cũ; thống nhất nhãn công việc và việc nhỏ.
- [x] Thêm service tìm kiếm theo user_id, giới hạn/nhóm kết quả; UI tìm kiếm và phím tắt, giữ navigation guard.
- [x] Test bulk ownership/recurrence/subtask/project/trash; triển khai lớp dịch vụ và chế độ chọn nhiều có busy/error/confirmation.
- [x] Rà soát, scripts/run_qa.py, native screenshots, báo nghiệm thu và xin duyệt bước 2.

## 2. Lịch và đồng bộ
- [x] Thiết kế chi tiết mô hình tuần/cả ngày/chuỗi và ngoại lệ tương thích snapshot cũ; không migration, xem 2026-12-02-calendar-contract.md.
- [x] TDD tính khoảng giờ/overlap/occurrence/ngoại lệ và round-trip Google giả lập; triển khai giao diện tuần.
- [x] Recovery/conflict API và UI có xem trước và bảo vệ revision; kiểm thử retry và callback sau unmount.
- [x] Kiểm tra bản dữ liệu cũ, QA 377/377 và native screenshots1280/1040; nghiệm thu trong 2026-12-02-phase2-progress.md, chuyển cổng duyệt bước 3.

## 3. Tài khoản và hoàn thiện
- [ ] Chốt hỗ trợ và xử lý hồ sơ giao dịch/xóa tài khoản; thiết kế xác thực lại và xóa dữ liệu có kiểm thử rollback.
- [ ] Sắp xếp nhóm Tài khoản, lịch sử gói/đơn/hỗ trợ; thêm UI tự xóa tài khoản.
- [ ] Kiểm tra accessibility, keyboard, primary actions và lỗi cạnh input trên toàn bộ luồng.
- [ ] Chạy QA sạch, lint/compile, screenshot; báo rõ các hệ điều hành/dịch vụ chưa được xác minh.

Không tự thay đổi triển khai production hoặc thực hiện thao tác xóa/thu tiền thật trong kế hoạch này.
