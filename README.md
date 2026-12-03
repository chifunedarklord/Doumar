<div align="center">

<img src="assets/ink-cat.png" alt="Trợ lý Doumar" width="100">

# TaskFlow · Doumar

**Quản lý công việc, sắp xếp lịch và theo dõi tiến độ trong một ứng dụng desktop.**

Python · Flet · SQLAlchemy · SQLite · Gemini · Google Calendar · VNPAY Sandbox

[Cài đặt](#cài-đặt-và-chạy) · [Tính năng](#tính-năng-hiện-tại) · [Cấu hình](#cấu-hình-dịch-vụ) · [Demo](#dữ-liệu-và-kịch-bản-demo) · [Kiểm thử](#kiểm-thử)

</div>

## Giới thiệu

**Doumar** là tên kho mã nguồn; **TaskFlow** là tên hiển thị trong ứng dụng. Dự án hỗ trợ sinh viên và người đi làm quản lý công việc cá nhân, chia nhỏ nhiệm vụ, lên lịch thực hiện, ghi nhận thời gian tập trung và lập kế hoạch với AI.

Giao diện ưu tiên danh sách dễ đọc, điều hướng cố định và chỉ hiển thị các thông tin cần thiết. Dữ liệu desktop được lưu cục bộ; đồng bộ tài khoản và các dịch vụ bên ngoài đi qua API.

**Trạng thái hiện tại:** bản demo chạy từ mã nguồn. Đã kiểm tra giao diện native trên Linux; chưa xác minh đầy đủ bộ cài Windows/macOS hoặc điều kiện phát hành thương mại. Thanh toán VNPAY trong luồng demo dùng **Sandbox**, không phải giao dịch tiền thật.

## Tính năng hiện tại

| Nhóm | Chức năng |
|---|---|
| **Công việc** | Tạo, sửa, nhân bản; mô tả, ghi chú, nhãn, ưu tiên và hạn hoàn thành; chia việc nhỏ; tìm kiếm và lọc. |
| **Thao tác hàng loạt** | Chọn nhiều công việc để hoàn thành, chuyển dự án hoặc đưa vào Thùng rác; báo rõ những mục không xử lý được. |
| **Dự án** | Nhóm công việc theo dự án và theo dõi tiến độ. |
| **Lịch** | Xem ngày/tuần, giờ trống; lịch cả ngày nhiều ngày; lịch lặp; sửa/xóa một lần hoặc cả chuỗi; xác nhận khi trùng giờ. |
| **Tập trung** | Bắt đầu/kết thúc phiên làm việc, ghi nhận thời lượng và tiến độ việc nhỏ. |
| **Chat AI** | Trao đổi với Doumar, đề xuất kế hoạch và xem trước công việc trước khi lưu; xử lý ảnh, tài liệu hoặc giọng nói theo quyền gói. |
| **Báo cáo** | Xem theo **ngày, tháng, năm** với ba bộ chọn riêng; số hoàn thành, quá hạn, tỷ lệ đúng hạn, thời gian tập trung, trạng thái, ưu tiên và tiến độ dự án. Biểu đồ năm tổng hợp theo 12 tháng. |
| **Google Calendar** | Liên kết tài khoản, đồng bộ lịch thực hiện; so sánh xung đột trước khi chọn bản giữ lại; xem trước và khôi phục lịch. |
| **Tài khoản và gói** | Đăng nhập, hồ sơ, đồng bộ; hiển thị gói và hạn dùng; ẩn Nâng cấp khi gói trả phí còn hiệu lực; nhắc gia hạn trong 7 ngày cuối khi app đang mở. |
| **Thanh toán demo** | Tạo đơn VNPAY Sandbox mới mỗi lần thanh toán, kiểm tra kết quả và hiện thông báo khi server xác nhận thành công. |
| **Dữ liệu** | Xuất CSV, sao lưu/khôi phục JSON, xóa mềm và phục hồi công việc qua Thùng rác. |
| **Nhắc việc** | Nhắc trong khi app mở; hỗ trợ tiến trình nền và khay hệ thống tùy cấu hình, quyền và hệ điều hành. |

### Quyền sử dụng theo gói

| Chức năng | Free | Plus | Pro |
|---|:---:|:---:|:---:|
| Công việc, việc nhỏ, lịch thủ công, báo cáo ngày, sao lưu | ✓ | ✓ | ✓ |
| Dự án, lịch lặp, đề xuất lịch, Chat AI | — | ✓ | ✓ |
| Báo cáo tháng và năm | — | ✓ | ✓ |
| AI với ảnh, tài liệu và giọng nói | — | — | ✓ |

Giá, ưu đãi, hạn mức AI và quyền gói được đối chiếu với server. Xem số tiền chính thức trong màn hình thanh toán; không chỉnh dữ liệu cục bộ để giả lập thanh toán thành công.

## Cài đặt và chạy

### Yêu cầu

- Python và môi trường desktop có giao diện đồ họa. Phiên bản đã kiểm tra: **Python 3.14, Flet 1.0.5 trên Linux**.
- Internet và cấu hình nhà cung cấp nếu sử dụng AI, đăng nhập Google, đồng bộ hoặc thanh toán.
- Với ngrok: cài chương trình vào `PATH` và cấu hình authtoken trên máy trước khi chạy.
- OCR cần Tesseract riêng; giọng nói cần thiết bị âm thanh và quyền hệ điều hành.

### Linux

```bash
git clone https://github.com/chifunedarklord/Doumar.git
cd Doumar
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r server/requirements.txt
.venv/bin/python scripts/demo_setup.py
.venv/bin/python main.py
```

### Windows PowerShell

```powershell
git clone https://github.com/chifunedarklord/Doumar.git
cd Doumar
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r server/requirements.txt
.\.venv\Scripts\python.exe scripts/demo_setup.py
.\.venv\Scripts\python.exe main.py
```

Các lệnh dưới đây dùng `python` để viết gọn; hãy dùng Python trong `.venv` hoặc kích hoạt môi trường trước khi chạy.

`demo_setup.py` tạo `.env` và `server/.env` nếu chưa có, kèm khóa mã hóa token Google ngẫu nhiên. Công cụ **không ghi đè cấu hình hiện có**. Điền thông tin dịch vụ trong `server/.env` để dùng các tích hợp tương ứng.

### Khi mở ứng dụng

- Với cấu hình demo cục bộ, app tự khởi động API tại `http://127.0.0.1:8787` và chờ API sẵn sàng.
- Nếu `TASKFLOW_PUBLIC_URL` là miền ngrok HTTPS hợp lệ, app tự khởi động tunnel đã được cấu hình trên máy.
- Nếu API/tunnel phù hợp đã chạy, app dùng lại. App chỉ dừng tiến trình do chính nó tạo khi đóng.
- Nếu `TASKFLOW_API_URL` trỏ máy chủ từ xa, app không tự tạo API cục bộ. Chế độ `--background` chỉ chạy nhắc việc.

Có thể chạy từng thành phần riêng:

```bash
python scripts/run_demo.py api
python scripts/run_demo.py app
python scripts/run_demo.py check
```

## Cấu hình dịch vụ

| Dịch vụ | Cấu hình chính trong `server/.env` |
|---|---|
| Gemini | `GEMINI_API_KEY`, `TASKFLOW_AI_MODEL` với model tài khoản được phép sử dụng. |
| Google OAuth và Calendar | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, các redirect URI và `TASKFLOW_TOKEN_ENCRYPTION_KEY`. Bật Calendar API và cấu hình người dùng thử nghiệm khi cần. |
| VNPAY Sandbox | `VNPAY_TMN_CODE`, `VNPAY_HASH_SECRET`, `TASKFLOW_PUBLIC_URL` để nhận callback từ bên ngoài. |
| Email khôi phục mật khẩu | Nhóm biến `SMTP_*`. |
| Database API | `TASKFLOW_SERVER_DB` cho SQLite; `TASKFLOW_SERVER_DATABASE_URL` nếu dùng MySQL/MariaDB. |

Callback Google mặc định của bản demo:

```text
http://127.0.0.1:8787/v1/auth/social/google/callback
http://127.0.0.1:8787/v1/google/callback
```

Địa chỉ callback phải khớp chính xác cấu hình OAuth. Đăng nhập Google và cấp quyền Calendar là hai thao tác riêng. Không thay khóa mã hóa token sau khi liên kết nếu chưa có kế hoạch chuyển đổi dữ liệu.

Callback VNPAY trên miền HTTPS của bạn:

```text
IPN:    /v1/webhooks/vnpay
Return: /payment-return
```

Trang Return trong trình duyệt không tự cấp gói. Server chỉ xác nhận thanh toán qua IPN hoặc truy vấn hợp lệ, có kiểm tra chữ ký và số tiền. Một trang Return lỗi chưa đủ để kết luận giao dịch thành công hay thất bại; kiểm tra lại đơn trong app.

Xem [hướng dẫn demo và cấu hình dịch vụ](docs/DEMO.md), [cấu hình triển khai](docs/SETUP.md) và [mẫu cấu hình server](server/.env.example). Một số phần ghi chép trong tài liệu demo mô tả các phiên bản trước; danh sách chức năng hiện tại nằm trong README này.

## Dữ liệu và kịch bản demo

Dữ liệu tài khoản và database **không được đưa lên GitHub**. Máy mới cần tạo tài khoản và cấu hình dịch vụ riêng.

Có công cụ thêm dữ liệu mẫu trong 365 ngày gần nhất, mỗi ngày 3–5 công việc, đủ bốn trạng thái và kèm các phiên tập trung. Dữ liệu được gắn nhãn `Demo` để phân biệt với công việc thật.

```bash
# Xem trước số lượng, không ghi dữ liệu.
python scripts/seed_demo_year.py --user-id YOUR_ACCOUNT_ID

# Thêm vào đúng tài khoản cục bộ đã tạo.
python scripts/seed_demo_year.py --user-id YOUR_ACCOUNT_ID --apply
```

Thay `YOUR_ACCOUNT_ID` bằng ID tài khoản desktop của bạn. Công cụ chỉ hỗ trợ SQLite cục bộ, tạo bản sao lưu trước khi ghi và giữ nguyên công việc đã có; chạy lại cùng kỳ không nhân đôi các ID mẫu. Chỉ dùng trên tài khoản dành cho demo.

Kịch bản trình diễn gợi ý:

1. Đăng nhập, tạo công việc có việc nhỏ, ưu tiên và hạn hoàn thành.
2. Tìm kiếm, lọc, chọn nhiều và chuyển vào dự án.
3. Tạo lịch; thử trùng giờ, lịch lặp và sửa riêng một lần.
4. Bắt đầu/kết thúc phiên tập trung rồi xem báo cáo ngày, tháng, năm.
5. Đồng bộ Google; so sánh hai bản khi có xung đột và thử khôi phục lịch.
6. Thanh toán VNPAY Sandbox, kiểm tra gói/hạn dùng và mở lại app.
7. Xuất dữ liệu, đưa công việc vào Thùng rác và khôi phục.

## Kiến trúc và lưu trữ

```text
Desktop Python / Flet
    ├── SQLite cục bộ
    └── API tài khoản, đồng bộ, AI và gói
          ├── SQLite demo hoặc MySQL/MariaDB
          ├── Gemini
          ├── Google OAuth / Google Calendar
          └── VNPAY Sandbox / các adapter thanh toán
```

| Vị trí | Nội dung |
|---|---|
| `main.py` | Khởi động app, điều hướng và vòng đời dịch vụ cục bộ. |
| `screens/`, `components/` | Các màn hình, bộ chọn thời gian, biểu đồ và thành phần giao diện. |
| `core/` | Nghiệp vụ công việc, lịch, tập trung, báo cáo, dữ liệu và đồng bộ. |
| `server/` | API, xác thực, AI, Google Calendar, thanh toán và quyền gói. |
| `scripts/` | Thiết lập, chạy demo, tạo dữ liệu mẫu và kiểm tra giao diện. |
| `tests/` | Kiểm thử nghiệp vụ, API, đồng bộ và trạng thái giao diện. |
| `docs/` | Tài liệu cấu hình, demo và ghi chép triển khai. |

Database mặc định:

- Desktop: `data/taskflow.db`.
- API demo: `server-data/taskflow.sqlite`.
- Nhật ký khởi động: `server-data/api-startup.log`, `server-data/ngrok-startup.log`.

Database desktop và API là hai kho khác nhau. Khi chuyển máy, không coi việc sao chép database desktop là đã sao lưu toàn bộ tài khoản, gói và dữ liệu server.

## Kiểm thử

```bash
# Kiểm tra cấu hình; không chứng minh dịch vụ ngoài đã kết nối thành công.
python scripts/demo_check.py

# Bộ kiểm thử tự động với database/cấu hình được cô lập.
python scripts/run_qa.py --label local-check

# Kiểm tra cú pháp Python.
python -m compileall -q core screens components utils server scripts main.py
```

Các bài kiểm tra giao diện cần môi trường desktop và dùng dữ liệu tạm:

```bash
python scripts/qa_workflow.py
python scripts/qa_calendar.py
python scripts/qa_report.py
```

Lượt kiểm tra trước khi đẩy mã ngày **03/12/2026**: **386/386 kiểm thử tự động đạt**. Giao diện công việc, lịch và báo cáo đã được kiểm tra native trên Linux, gồm cửa sổ 1280/1040 px. Kết quả tự động dùng dịch vụ giả lập không thay thế kiểm tra Google, Gemini hoặc thanh toán Sandbox thực tế.

## Giới hạn hiện tại

- Chuỗi lịch có ngoại lệ cho phép đổi tên cả chuỗi; thay đổi cấu trúc giờ/ngày/quy tắc có thể bị từ chối để bảo toàn các lần chỉnh riêng. Có thể sửa từng lần hoặc tạo chuỗi mới.
- Truy vấn lịch giới hạn 366 ngày/1.000 lần xuất hiện; cảnh báo trùng cho lịch lặp xét trong phạm vi hữu hạn 366 ngày.
- Lịch chỉnh riêng sau khi phục hồi trở thành sự kiện độc lập. App không ghi đè lịch mới hơn khi khôi phục.
- Báo cáo lọc công việc được tạo, có hạn hoặc hoàn thành trong kỳ. Trạng thái hiển thị là **trạng thái hiện tại**, không phải lịch sử trạng thái tại ngày quá khứ.
- Nhắc gia hạn cần app đang mở. Phiên tập trung đang chạy không được chuyển tiếp giữa thiết bị.
- Bộ cài, ký phát hành và tích hợp hệ điều hành Windows/macOS chưa được xác minh đầy đủ. Tính năng tự xóa tài khoản và các hạng mục phát hành còn trong kế hoạch hoàn thiện.

## Bảo mật và sử dụng mã nguồn

Không commit `.env`, khóa AI, thông tin merchant, token, database hoặc bản sao lưu. Khóa dịch vụ thuộc cấu hình server; quyền gói được server xác minh. Ngrok phục vụ demo, không thay thế hạ tầng production.

Kho hiện chưa kèm giấy phép phân phối mã nguồn. Liên hệ chủ dự án trước khi tái phân phối hoặc sử dụng thương mại. Avatar mèo thủy mặc là tài nguyên của dự án; icon chức năng sử dụng Material.
