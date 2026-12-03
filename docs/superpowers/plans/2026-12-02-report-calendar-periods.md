# Báo cáo chọn ngày, tháng và năm

Người dùng yêu cầu mở lịch chọn ngày và xem thống kê ngày/tháng/năm. Giữ Python/Flet và dữ liệu báo cáo hiện có, không đổi schema hay dữ liệu tài khoản.

- Giữ Hôm nay, 7 ngày, 30 ngày; thêm Theo ngày/Theo tháng/Theo năm và native DatePicker. Chọn một ngày để xác định tháng/năm cần xem.
- Kỳ lịch dùng [bắt đầu, kết thúc exclusive), so sánh kỳ lịch trước; hỗ trợ tháng nhuận, giao năm và timezone. Thời gian local không có offset được hiểu theo timezone hồ sơ; timestamp có offset được chuyển múi giờ.
- Số hoàn thành/focus theo timestamp; focus qua ngày được chia đúng. Với kỳ lịch, cohort công việc được tạo/có hạn/hoàn thành trong kỳ. Trạng thái và dự án là trạng thái hiện tại của cohort, không bịa lịch sử trạng thái.
- Biểu đồ năm gom12 tháng, chi tiết vẫn theo ngày. Giữ quyền advanced_reports cho tháng/năm và30 ngày.
- TDD ranh giới ngày/tháng nhuận/năm, naive timezone, session không thay đổi ngày kết thúc kỳ, UI period/anchor và quyền hiện có. Rà soát độc lập phát hiện biến end bị dùng lại trong chia session; đã sửa segment_end và regression.
- Native scripts/qa_report.py: chụp1280/1040, ngày/tháng/năm và chọn DatePicker PASS; kiểm tra ảnh thực tế sau khi sửa Expanded trong Wrap ở header. Ảnh reports/qa/report/report-day.png, report-month.png, report-year.png.
- QA cuối scripts/run_qa.py --label report-calendar-periods:385/385 PASS. Ruff --select F các module report:PASS; compile PASS.

## Điều chỉnh theo phản hồi người dùng

Bỏ ba bộ lọc Hôm nay/7 ngày/30 ngày khỏi UI, mặc định Theo ngày. ReportPeriodPicker có ba giao diện riêng: lịch ngày, lưới12 tháng với điều hướng năm, lưới12 năm với điều hướng nhóm. Tháng/năm chọn trực tiếp, không buộc chọn ngày. Giữ tính năng rolling trong helper để tương thích các lời gọi cũ.

Biểu đồ dùng vùng cột cao cố định160px và vùng nhãn24px, nhãn không xuống dòng; các cột ngắn/dài cùng đường chân. Đã xem ảnh thực tế report-year-bars.png và picker-month/year.png ở1040px. QA mới report-pickers-alignment:386/386 PASS; native các bộ chọn PASS; Ruff F và compile PASS.
