# Báo cáo công việc đầy đủ

Phạm vi đã duyệt: dữ liệu thật, bộ lọc 1/7/30 ngày, chỉ số hoàn thành/đúng hạn/tập trung, biểu đồ hoàn thành ngày/trạng thái/ưu tiên/dự án/tập trung, danh sách quá hạn và sắp hạn. Giữ quyền advanced_reports cho 30 ngày, giữ giao diện Flet trắng đen, không thêm dữ liệu mẫu vào tài khoản.

Kiến trúc: core/reporting.py tổng hợp thuần từ Task/Project/session; components/report_charts.py tạo SVG biểu đồ hình học cục bộ có nhãn dữ liệu; screens/report_screen.py bố cục responsive và trạng thái rỗng/lỗi. desktop_screen.build_report giữ điểm vào tương thích. Không thêm thư viện runtime.

- [x] Viết và chạy test cách tính: kỳ hiện tại/trước, đúng hạn so với completed_at, trạng thái hiện tại, dự án, ưu tiên, phiên đã kết thúc và dữ liệu rỗng.
- [x] Triển khai tổng hợp và biểu đồ; đọc đầy đủ các phiên của tài khoản (limit=None) để tránh giới hạn 100 phiên làm sai báo cáo.
- [x] Tích hợp UI, chú thích phạm vi số liệu, danh sách hành động và làm mới.
- [x] Kiểm thử hồi quy và chụp giao diện thật ở kích thước thường/nhỏ nếu runtime hỗ trợ; chỉnh lỗi quan sát được.

Xác minh: 12 kiểm thử báo cáo đạt; bộ 299 test có 298 đạt và lỗi có sẵn test_password_change_validation (user None). Chụp và xem cửa sổ Flet thực tế 1280×900, 1040×800 với chiều rộng thanh bên được trừ ra, 7/30 ngày, danh sách hành động và trạng thái rỗng. Đã sửa Wrap + Expanded gây vùng trống và thay SVG stroke-dasharray bằng arc paths để Flutter vẽ đúng phân đoạn. QA fixtures chỉ nằm trong database tạm, không tạo dữ liệu mẫu trong tài khoản.

Đã áp dụng và chụp lại với readable() giống app thật (cỡ chữ tối thiểu 16); đổi nhãn trục 30 ngày sang dãy mốc riêng để tránh chữ bị dồn. Header, số liệu và danh sách không tràn tại kích thước kiểm tra. Script tái lập: scripts/qa_report.py; ảnh: reports/qa/report/.
