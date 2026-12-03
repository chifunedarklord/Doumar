# Khôi phục quyền đã mua sau khi mở lại app

Điều tra: entitlement server vẫn Pro tới 01/01/2027; kho SecretService hoạt động. main khôi phục token nhưng không refresh access cache; cache miss được biểu diễn pending/free và UI trông như mất Pro.

- [x] AuthService.restore_current_user khôi phục phiên và xác minh entitlement trước khi chọn màn hình; thiếu credential yêu cầu đăng nhập, không giả định cached user là phiên server.
- [x] main dùng bước khôi phục mới.
- [x] Nâng cấp phân biệt chưa xác minh gói với Free đã xác minh; không đề xuất mua lại khi chưa xác minh.
- [x] Bốn kiểm thử restore đạt; hai tiến trình Python thực tế độc lập đều khôi phục Pro verified, hạn 2027-01-01. Không sửa entitlement, tạo đơn hoặc in token.

Bộ kiểm thử: 303 ca, 302 đạt; lỗi có sẵn test_password_change_validation (user None). Kiểm tra cú pháp đạt.
