# Hoàn thiện chức năng và giao diện TaskFlow

## Yêu cầu đã được người dùng chấp thuận

Hoàn thiện tất cả đề xuất trong trao đổi: xóa tài khoản/dữ liệu; phục hồi đồng bộ; quản lý gói/giao dịch/hỗ trợ; tìm kiếm toàn bộ; thao tác hàng loạt; lịch tuần, lịch lặp, cả ngày; thống nhất tên gọi, nút chính, nhóm tài khoản, trạng thái và thao tác bàn phím/cửa sổ nhỏ. Giữ giao diện gọn, chỉ hiển thị thông tin thiết yếu.

## Hiện trạng và hướng thực hiện

Giữ Python/Flet, lớp dịch vụ/SQLAlchemy và database hiện tại. Đây là mở rộng hệ thống hiện có; không thay đổi quyền gói hoặc quy tắc tính tiền ngoài phạm vi tính năng quản lý gói. Phần recurrence và conflict đã tồn tại ở task_rules.py/google_calendar.py; phát triển tiếp, có kiểm thử tương thích. Dữ liệu Task hiện có được giữ nguyên: Task là Công việc, subtask là Việc nhỏ, Project là Dự án. "Thư mục" hiện chỉ là cách trình bày Task, không tạo thêm cấp dữ liệu mới.

Cách triển khai từng luồng hoàn chỉnh được chọn vì có thể kiểm thử và quay lại bản trước theo từng nhóm. Một lần thay đổi toàn bộ mô hình/UI sẽ khiến khó phân biệt lỗi thao tác với lỗi đồng bộ và làm tăng rủi ro với dữ liệu hiện có.

## Giai đoạn 1 — Công việc và thao tác hằng ngày

- Thống nhất nhãn UI Công việc / Việc nhỏ / Dự án; giữ ID và cấu trúc lưu trữ để không mất dữ liệu cũ.
- Tìm kiếm trong tài khoản đang đăng nhập: tiêu đề, mô tả, ghi chú công việc, việc nhỏ và dự án. Kết quả chỉ rõ loại và mở đúng bản ghi. Tìm không phân biệt hoa/thường; không gọi AI hoặc tìm trong tài khoản khác.
- Chế độ chọn nhiều: hoàn thành, đổi dự án, chuyển Thùng rác. Hoàn thành giữ quy tắc việc nhỏ/lịch lặp hiện có. Các lệnh kiểm tra quyền sở hữu, xác nhận xóa mềm, xử lý nguyên tử hoặc báo rõ phần thất bại; không xóa vĩnh viễn hàng loạt ngầm.
- Nút chính/nhãn/trạng thái nhất quán, phím tắt không chiếm bàn phím khi nhập nội dung. Hành động Ctrl+F mở tìm kiếm khi không có form chưa lưu hoặc tuân thủ navigation guard hiện có.

Điều kiện đạt: dữ liệu cũ mở đúng, tìm kiếm không rò dữ liệu, chọn nhiều không làm sai trạng thái/dự án/recurrence; có empty/error/busy states và ảnh cửa sổ nhỏ.

## Giai đoạn 2 — Lịch và đồng bộ

- Thêm lịch tuần bên cạnh ngày; điều hướng tuần, về hôm nay, hiển thị lịch thực hiện/giờ trống, nhấn để mở/sửa.
- Hiển thị cảnh báo trùng giờ rõ ràng trước lưu; không tự di chuyển hoặc xóa lịch người dùng.
- Hoàn thiện mô hình cả ngày và lịch lặp với ngày kết thúc/ngoại lệ; phân biệt sửa một lần với cả chuỗi. Không triển khai bằng sao chép vô hạn các công việc. Việc nhập/xuất Google giữ timezone và ý nghĩa ngày kết thúc exclusive.
- Màn hình sự cố đồng bộ: trạng thái, xung đột, hai phiên bản và lựa chọn bản cần giữ; đọc các calendar_recovery đang có, xem trước rồi khôi phục. Phục hồi không sinh trùng event hoặc tự ghi đè bản mới hơn.

Điều kiện đạt: CRUD hai chiều, mất mạng/retry, qua nửa đêm/múi giờ, cả ngày nhiều ngày, chuỗi lặp và ngoại lệ; stale callback và tài khoản chuyển đổi không cập nhật sai UI.

## Giai đoạn 3 — Tài khoản, gói và chất lượng sử dụng

- Nhóm Tài khoản thành Hồ sơ / Gói đăng ký / Kết nối / Bảo mật, ưu tiên thông tin gói và hạn dùng đã xác minh.
- Lịch sử giao dịch truy cập được từ Tài khoản cho cả paid/failed/pending; kiểm tra đúng đơn cũ; Gia hạn theo quyền hiện tại, hiển thị mã giao dịch và đường hỗ trợ cấu hình sẵn (không bịa email hoặc gửi thông tin tự động).
- Tự xóa tài khoản: xác thực lại, giải thích phạm vi, đề nghị xuất dữ liệu, xác nhận riêng có tên tài khoản. Thu hồi phiên/token và liên kết, xóa dữ liệu cá nhân/task/chat/các bản sao đồng bộ thuộc tài khoản. Làm rõ cách xử lý hồ sơ giao dịch trước khi thực hiện; không tự xóa lịch Google ngoài lựa chọn đã xác nhận. Có bài kiểm thử toàn bộ quan hệ dữ liệu và tài khoản khác không bị ảnh hưởng.
- Hoàn thiện nhãn màu trạng thái có chữ/biểu tượng, focus Tab, Enter/keyboard, lỗi cạnh ô nhập và một hành động chính mỗi màn. Kiểm tra 1280/1040px, cỡ chữ ứng dụng, trạng thái rỗng/lỗi/mất mạng.

## Bảo vệ và xác minh

Không thực hiện xóa tài khoản, giao dịch thật, triển khai hoặc gửi tin nhắn trong quá trình xây dựng. Tất cả thao tác phá hủy do tính năng mới cung cấp cần xác nhận cụ thể trong app. Kiểm thử dùng database tạm và dịch vụ giả lập ở ranh giới ngoài; giao diện dùng dữ liệu thật của tài khoản khi chạy bình thường. Dùng scripts/run_qa.py để cô lập cấu hình, lint/compile, chụp Flet native và rà soát mã sau từng giai đoạn.

## Điều cần quyết định khi đến giai đoạn tương ứng

Đường hỗ trợ và chính sách xử lý hồ sơ giao dịch khi xóa tài khoản cần lấy từ chủ ứng dụng trước khi chốt giai đoạn 3. Không cản trở công việc ở giai đoạn 1–2. Phát hành production và thay Sandbox là công việc riêng cần kế hoạch phát hành đã kiểm chứng.

## Cổng duyệt

AGENTS.md do người dùng cung cấp yêu cầu duyệt trước mỗi giai đoạn chính. Người dùng đã chấp thuận phạm vi tổng thể; thứ tự và điều kiện nghiệm thu chi tiết ở tài liệu này được trình duyệt trước triển khai giai đoạn 1. Sau mỗi giai đoạn báo kết quả, bằng chứng và xin duyệt giai đoạn tiếp theo.
