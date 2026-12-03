# Giai đoạn 2 — lịch và đồng bộ

Người dùng cho tiếp tục ngày 02/12/2026. Giữ Python/Flet/SQLAlchemy và nhánh đang có dữ liệu thay đổi; không reset, stage, commit hay sửa schema. Hợp đồng tích hợp: 2026-12-02-calendar-contract.md.

## Đã triển khai

- Lịch ngày/tuần, hôm nay/kỳ trước/sau, ngày chọn, giờ trống trong giờ làm việc, cảnh báo trùng giờ có xác nhận riêng trước lưu.
- Sự kiện cả ngày nhiều ngày; RRULE DAILY/WEEKLY/MONTHLY/YEARLY, RDATE/EXDATE, timezone/DST; mở rộng hữu hạn, không tạo task vô hạn.
- Sửa/xóa riêng một lần hoặc cả chuỗi; revision/account ownership, metadata cùng transaction. Đề xuất sau khi người dùng sửa được đổi thành lịch thủ công để planner không thay thế.
- Trang Đồng bộ và khôi phục từ Lịch/Dữ liệu. Xem trước bản cũ (cả định dạng local và Google), xác nhận rồi phục hồi; không ghi đè lịch mới hoặc nhân bản cùng bản phục hồi. Lần lặp bị xóa có bản phục hồi riêng.
- Google import/export cả ngày và chuỗi; ngoại lệ đổi/xóa được bảo toàn. So sánh hai bản trước chọn; expected_version và kiểm tra lại local/remote tại sync chặn lựa chọn đã cũ. Có Đồng bộ ngay.

## Rà soát và kiểm chứng

- Rà soát độc lập tái hiện lỗi giữ TaskFlow không PATCH khi local bằng baseline, và restored override trỏ master đã xóa. Đã sửa với regression RED→GREEN. Restored override là lịch độc lập, có thông báo trong preview.
- Sửa UI parent biến mất giữa lúc tải và mở; đóng dialog khi unmount; callback cũ không resolve; modal editor tránh nhấp ra ngoài mất form. Bổ sung preview thời gian Google/all-day end inclusive.
- `scripts/run_qa.py --label phase2-final`: **377/377 PASS**, 0 fail/error/skip, báo cáo reports/qa/phase2-final.json; chạy với DB/cấu hình tạm.
- Ruff `--select F` các module core/view/UI/QA mới: PASS. Compile các module tích hợp và `git diff --check`: PASS.
- `scripts/qa_calendar.py`: PASS trên native Linux Flet ở1280/1040, tuần/ngày, overlap chưa xác nhận không ghi, sửa riêng một occurrence, preview/restore, compare conflict. Ảnh reports/qa/calendar. Capture trong dialog dùng Screenshot của Flet; không phụ thuộc chụp desktop. Engine có warning lúc đóng cửa sổ sau PASS.

## Giới hạn rõ ràng

- Google/API ngoài được giả lập trong kiểm thử; chưa xác minh tài khoản Google thật nhiều thiết bị hoặc artifact Windows/macOS. Không tuyên bố đủ điều kiện phát hành production.
- Overlap lịch lặp kiểm tra tối đa366 ngày từ ngày bắt đầu; truy vấn cũng giới hạn366 ngày/1000occurrence.
- Chuỗi đã có ngoại lệ chỉ sửa toàn chuỗi phần tên; đổi cấu trúc giờ/ngày/quy tắc bị từ chối rõ để giữ ngoại lệ. Có thể sửa từng lần hoặc tạo chuỗi mới.
- Phục hồi tạo ID mới; ngoại lệ khôi phục là lịch độc lập. Recovery chỉ có dữ liệu task mà thiếu khoảng lịch yêu cầu phục hồi công việc trước.
- Chưa thực hiện giai đoạn3. Cần người dùng duyệt và chốt đường hỗ trợ/chính sách giữ hồ sơ giao dịch khi xóa tài khoản trước khi hoàn thiện tính năng đó. Không xóa tài khoản hoặc thanh toán thật trong quá trình kiểm thử.
