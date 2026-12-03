# Giai đoạn 2 — hợp đồng tích hợp lịch

Người dùng cho tiếp tục ngày 02/12/2026. Baseline giai đoạn 1: scripts/run_qa.py --label phase1-checkpoint => 330/330 PASS.

Ruling: dùng metadata preference calendar_meta:<block_id> trong memories hiện có; không thêm cột hay đổi schema. ScheduleBlockModel giữ bản gốc của sự kiện/chuỗi; occurrence chỉ được sinh theo khoảng truy vấn hữu hạn, không sao chép vô hạn task. python-dateutil>=2.9,<3 dùng để mở rộng RFC5545.

## API dùng chung

core/calendar_rules.py (thuần, không import DB):
- metadata_for(memories, block_id) -> dict (giải mã preference calendar_meta:<id>, default {}).
- put_metadata(payload, block_id, meta, updated_at=None) -> None: cập nhật memories của payload, confidence1, timestamp ISO.
- google_fields(block, meta, timezone) -> dict với start/end và recurrence nếu có. all_day dùng date và end exclusive; timed dùng dateTime/timeZone.
- event_fields(event, timezone) -> (start_at, end_at, meta): naive ISO local trong timezone hồ sơ, meta gồm all_day bool, recurrence list[str], timezone str; hỗ trợ nhiều ngày.
- expand_blocks(blocks, memories, start_day, end_day, timezone='Asia/Ho_Chi_Minh') -> list[dict]: khoảng ngày đầu/cuối inclusive; cap366 ngày/1000 occurrence; trả bản ghi id, base_id, occurrence_start (ISO local gốc), title, start_at,end_at,task_id,source,updated_at,all_day,recurrence. Occurrence id cho chuỗi là baseid@startISO, single id là baseid.
- validate_metadata(meta) -> dict: chỉ RRULE FREQ DAILY/WEEKLY/MONTHLY/YEARLY, RDATE/EXDATE; chặn tần suất giây/phút/giờ và dữ liệu không hợp lệ/quá lớn. Giữ các BY* chuẩn được dateutil hỗ trợ, không làm mất ngoại lệ Google.

Metadata: {all_day:bool, recurrence:list[str], timezone:str, series_parent?:base_id, original_start?:ISO}. Sửa một occurrence: EXDATE trên master + một block độc lập stable ID có series_parent/original_start (Google export thành exception materialized rõ ràng, không nhân bản cả chuỗi). Xóa một occurrence chỉ EXDATE. Sửa/xóa toàn chuỗi có lựa chọn riêng, revision guard. Không âm thầm mất override khi sửa master.

core/calendar_service.py:
- CalendarService.get(user_id,event_id) -> dict base block + all_day/recurrence/timezone.
- CalendarService.events(user_id,start_day,end_day) -> occurrences theo contract trên, bỏ linked task done/cancelled như export.
- CalendarService.save(user_id,event,event_id=None,scope='series',occurrence_start=None,expected_revision=None,allow_overlap=False) -> base block id. event chứa title,start_at,end_at,task_id?,all_day,recurrence(list[str]),timezone?. Check user ownership/revision; series mới cần recurrence feature; timestamps/metadata save cùng transaction. Overlap trước lưu phải báo rõ, không tự xóa. allow_overlap chỉ dùng sau xác nhận UI.
- CalendarService.remove(user_id,event_id,scope='series',occurrence_start=None,expected_revision=None) -> None; archive block+calendar_meta để phục hồi, marker xóa/suppression tương thích Google.
- CalendarService.recovery(user_id) -> [{key,title,start_at?,end_at?,value,updated_at}]; đọc calendar_recovery:* hiện có.
- CalendarService.restore(user_id,key,expected_updated_at,allow_overlap=False) -> id: preview/check bản mới hơn và tránh duplicate; không overwrite task/slot mới. Tạo bản lịch khôi phục an toàn, lưu marker đã phục hồi hoặc xóa recovery sau thành công.

Workspace.blocks(user_id,day) gọi events(day,day) để planner và daily filter tính đúng occurrence; khi day=None giữ raw base cho editor/backup. Không có cycle: CalendarService không gọi Workspace.blocks; đọc ORM trực tiếp.

## Chia file

Task A: calendar_rules/service + Workspace.blocks + snapshot validation + tests. Không sửa workspace_screen.py hay server/google_calendar.py.
Task B: server/google_calendar.py tích hợp contract, import/export series/all_day và remote exception/cancel; recovery giữ metadata; tests độc lập. Không sửa core/calendar_rules.py/service.py hoặc UI.
Root: giao diện lịch tuần/ngày, editor form một lần/cả chuỗi, preview conflict/recovery và native QA; tích hợp cuối, kiểm tra/rà soát toàn bộ.

Task A/B có thể phối hợp qua hợp đồng này; nếu cần đổi API phải báo root trước. Không commit/stage các thay đổi có sẵn, không dùng credentials thật hoặc gọi Google thật trong test.
