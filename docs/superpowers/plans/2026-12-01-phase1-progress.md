# SDD ledger — plan: docs/superpowers/plans/2026-12-01-product-completion.md

Giai đoạn 1 được người dùng duyệt ngày 01/12/2026. Spec: ../specs/2026-12-01-product-completion-design.md.

Ruling: tiếp tục workspace hiện có trên nhánh codex/demo-restore (không phải main); có nhiều thay đổi chưa commit của các tính năng người dùng đang chạy. Không chuyển checkout hoặc stage/commit toàn bộ trạng thái để tránh tách bản app khỏi dữ liệu/mã đã kiểm chứng.
Ruling: bulk xử lý từng công việc qua dịch vụ hiện có với optimistic revision; trả succeeded/failed rõ ràng, giữ các mục lỗi đã chọn. Không tuyên bố nguyên tử cả nhóm và không tự hoàn tác mục đã lưu thành công.
Pre-flight: tìm kiếm và bulk dùng chung Task/ProjectService, mọi đọc/ghi lọc user_id; UI giữ navigation guard và route ID hiện tại. Thuật ngữ chỉ đổi nhãn, không migration.

- Baseline: bộ QA cô lập gần nhất 309/309 đạt (release-readiness).
- Task 1: terminology + search — đang thực hiện.
- Task 2: bulk actions — chờ.
- Task 3: keyboard, native verification, whole-change review — chờ.


Ruling: gói bulk complete/trash từ chối việc có phiên tập trung đang chạy, không tự dừng đồng hồ. Kiểm tra được thực hiện trong transaction dùng chung khóa tài khoản với TaskFocus.start, để phiên bắt đầu trong lúc batch chạy cũng được bảo vệ.
Task 1: complete — terminology + account-scoped search, child deep links and Ctrl+F guard. Search unit tests passed.
Task 2: complete — bulk complete/project/trash, stale revision and per-record outcomes; recurrence and active-focus protection proven by real temporary DB tests.
Task 3: complete — review found retained-control remount and focus-start race; both reproduced RED then fixed GREEN. In-flight result retention tested.
Verification: scripts/run_qa.py --label phase1-final => 330/330 PASS; ruff E9,F63,F7,F82 PASS; diff --check PASS. Native qa_workflow.py exercised complete/project/trash, partial error, tab remount, search child deep link and dirty-editor shortcut at 1280/1040. Screenshots in reports/qa/workflow; data only in temporary DB. Windows native remains unverified.
Giai đoạn 2 chưa bắt đầu, chờ người dùng duyệt theo AGENTS.md.
