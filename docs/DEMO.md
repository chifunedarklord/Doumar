# Hướng dẫn demo Doumar — Windows và Linux

Ngày chuẩn bị: 27/11/2026. Giữ Free/Plus/Pro. Gemini, OAuth, đồng bộ và VNPAY kết nối dịch vụ thật; VNPAY chỉ dùng Sandbox.

## 1. Chuẩn bị môi trường

Dùng Python 3.14 và mã nguồn cùng phiên bản trên hai máy. Demo trên một máy tại một thời điểm; database của API ở máy nào thuộc máy đó. Muốn chuyển dữ liệu sang máy khác cần sao lưu API khi đã dừng tiến trình, không chỉ sao chép database desktop.

Linux, tại thư mục dự án:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r server/requirements.txt
.venv/bin/python scripts/demo_setup.py
```

Windows PowerShell:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r server/requirements.txt
.\.venv\Scripts\python.exe scripts/demo_setup.py
```

Các lệnh Python dưới đây dùng `.venv/bin/python` trên Linux; Windows thay bằng `.\.venv\Scripts\python.exe`. Không cần kích hoạt PowerShell script.

`demo_setup.py` tạo `.env` desktop, `server/.env` cùng khóa mã hóa token Google ngẫu nhiên, không ghi đè file đã có. Đừng đổi khóa mã hóa sau khi liên kết Google; nếu đổi phải ngắt và liên kết lại. Cả hai file `.env` đều bị Git bỏ qua. Không đưa khóa vào slide, ảnh chụp hay chat.

## 2. Gemini thật

1. Mở `server/.env` bằng trình soạn thảo trên máy.
2. Nhập khóa đã có vào `GEMINI_API_KEY=`.
3. `TASKFLOW_AI_MODEL` chọn model mà tài khoản được cấp. Mã hiện dùng `gemini-3.1-flash-lite`; nếu API từ chối model, đổi sang model được liệt kê trong tài khoản Gemini, không coi việc có key là đã kết nối.
4. Kiểm tra riêng (có thể dùng quota/tính phí Gemini):

```bash
.venv/bin/python scripts/demo_check.py --live-gemini
```

`live_gemini: PASS` chứng minh một lời gọi thật thành công, không chứng minh mọi kế hoạch đều đúng. Kiểm tra cấu hình khác còn thiếu thì mã thoát vẫn là 1; đọc từng mục.

AI ở ứng dụng vẫn cần tài khoản Plus/Pro đúng quyền. Nâng gói bằng thanh toán Sandbox ở bước 5; không dùng cấp quyền giả để thay cho thanh toán.

## 3. Google OAuth — đăng nhập và Calendar

1. Mở [Google Cloud Console](https://console.cloud.google.com/), tạo/chọn project.
2. Vào APIs & Services → Library, bật **Google Calendar API**.
3. Trong Google Auth Platform/OAuth consent screen, điền tên Doumar Demo và email hỗ trợ. Dùng đối tượng External ở trạng thái Testing nếu tài khoản cá nhân; thêm email sẽ dùng demo vào Test users/Audience.
4. Tạo OAuth client loại **Web application**. Không chọn Desktop application vì mã hiện nhận callback ở API.
5. Thêm chính xác hai Authorized redirect URIs, không thêm dấu `/` ở cuối:

```text
http://127.0.0.1:8787/v1/auth/social/google/callback
http://127.0.0.1:8787/v1/google/callback
```

6. Nhập Client ID và Client secret vào `server/.env`:

```dotenv
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
GOOGLE_LOGIN_REDIRECT_URI=http://127.0.0.1:8787/v1/auth/social/google/callback
GOOGLE_REDIRECT_URI=http://127.0.0.1:8787/v1/google/callback
```

7. Quyền đăng nhập dùng OpenID/email/profile; Calendar xin riêng `https://www.googleapis.com/auth/calendar.app.created` khi bấm liên kết. Ứng dụng chỉ quản lý lịch chuyên dụng tên **TaskFlow**, không tự sửa lịch cá nhân khác.
8. Khởi động lại API sau khi đổi cấu hình. Mở desktop → Đăng nhập Google → chấp thuận trong trình duyệt → quay lại app.
9. Vào Cài đặt → Google Calendar → Liên kết Google → cấp quyền → Kiểm tra kết nối → Đồng bộ Google.

Google yêu cầu redirect URI khớp chính xác và cho phép HTTP ở loopback khi phát triển: [OAuth web server](https://developers.google.com/identity/protocols/oauth2/web-server). Ý nghĩa phạm vi lịch: [Calendar scopes](https://developers.google.com/workspace/calendar/api/auth).

Nếu email trùng tài khoản mật khẩu có sẵn, không giả định app sẽ liên kết danh tính tự động; sử dụng tài khoản Google demo riêng. Token Google mã hóa nằm ở server, không gửi xuống desktop.

## 4. API và đồng bộ thật trên máy

Chỉ cần chạy app; app tự khởi động API cục bộ và chờ sẵn sàng trước khi mở giao diện. API tự chạy dịch vụ Google Calendar mỗi 60 giây:

```bash
.venv/bin/python main.py
# Hoặc: .venv/bin/python scripts/run_demo.py app
```

Windows dùng `.\.venv\Scripts\python.exe main.py`. Nếu API đã chạy, app dùng lại và không dừng API đó khi thoát. Nếu app tự tạo API, app sẽ dừng tiến trình đó khi đóng. Chế độ `--background` chỉ chạy nhắc việc, không khởi động API.

Khi API không khởi động được (ví dụ cổng bị chiếm), app báo lỗi và đường dẫn nhật ký `server-data/api-startup.log`. Khi `TASKFLOW_API_URL` trỏ API từ xa, app không tạo server cục bộ. Chưa đặt URL thì mặc định `http://127.0.0.1:8787`.

Có thể tiếp tục chạy API riêng bằng `.venv/bin/python scripts/run_demo.py api` để giữ API hoạt động sau khi đóng app. Cấu hình Google/VNPAY vẫn lấy từ `server/.env`. Với `TASKFLOW_PUBLIC_URL` là tên miền ngrok HTTPS, app cũng tự bật tunnel sau khi API sẵn sàng.

API lắng nghe `127.0.0.1:8787`, SQLite API ở `server-data/taskflow.sqlite`; desktop ở `data/taskflow.db`. Kiểm tra sức khỏe:

```bash
.venv/bin/python scripts/demo_check.py --live-api
```

Tạo tài khoản qua API bằng desktop; không dùng tài khoản cục bộ cũ để giả lập đồng bộ. Thay đổi được gửi theo tài khoản. Một máy chạy API này là đủ để demo, không cần thuê máy chủ.

Không chạy đồng thời hai desktop với cùng database local để chứng minh đồng bộ. Muốn demo hai bản độc lập trên một máy, đặt `DATABASE_URL` khác nhau cho mỗi tiến trình và cùng `TASKFLOW_API_URL`, rồi đăng nhập cùng tài khoản.

## 5. VNPAY Sandbox — không chuyển tiền thật

1. [Đăng ký merchant môi trường test](https://sandbox.vnpayment.vn/devreg/) bằng email của bạn.
2. Nhận `vnp_TmnCode` và `vnp_HashSecret` từ VNPAY, điền riêng trên máy:

```dotenv
VNPAY_TMN_CODE=...
VNPAY_HASH_SECRET=...
```

3. API loopback không nhận được IPN từ Internet. Cài ngrok vào PATH và cấu hình authtoken một lần theo tài khoản của bạn (`ngrok config add-authtoken YOUR_TOKEN`), hoặc đặt `NGROK_AUTHTOKEN` riêng trong `server/.env`. Không chia sẻ token. Khi chạy app, app tự mở tunnel ngrok đến API local bằng đúng `TASKFLOW_PUBLIC_URL`; không chọn tên miền ngẫu nhiên hay đổi URL đơn cũ. Tên miền phải thuộc tài khoản ngrok của bạn. Chỉ dùng dữ liệu demo.

   App kiểm tra tunnel qua inspector mặc định `http://127.0.0.1:4040` và kiểm tra `/health` trên URL HTTPS. Giữ inspector mặc định trong cấu hình ngrok. Tunnel đúng đã chạy sẽ được dùng lại. Tunnel sai tên miền/cổng sẽ báo lỗi thay vì tự sửa hoặc dừng tiến trình của bạn. App tắt API/ngrok do chính nó tạo khi đóng; tunnel do bạn chạy riêng vẫn giữ nguyên. Nếu lỗi, xem `server-data/ngrok-startup.log` (token sai/thiếu, lỗi mạng, tên miền không thuộc tài khoản...). Nếu API là remote hoặc public URL không phải ngrok, app không quản lý tunnel đó.
4. Đặt URL HTTPS của tunnel vào `TASKFLOW_PUBLIC_URL`, không có `/` cuối. Đăng ký IPN với VNPAY:

```text
GET https://YOUR-TUNNEL/v1/webhooks/vnpay
Return: https://YOUR-TUNNEL/payment-return
```

5. Khởi động lại API. Vào Nâng cấp → chọn Plus/Pro → phương thức **VNPAY Sandbox · thử nghiệm** → tạo đơn → mở trang thanh toán.
6. Chỉ dùng thông tin thẻ test do [demo chính thức VNPAY](https://sandbox.vnpayment.vn/apis/vnpay-demo/) cung cấp, không nhập thẻ thật. Endpoint mã nguồn khóa cứng về `sandbox.vnpayment.vn`.
7. Mỗi lần bấm **Tạo đơn thanh toán** với VNPay Sandbox sẽ tạo một đơn mới và tự mở link mới (hạn 15 phút). Đơn cũ vẫn được giữ trong Lịch sử giao dịch; chọn Mở đơn → Kiểm tra thanh toán để kiểm tra riêng. App không tự hủy hay tự xác nhận thanh toán. Nếu đơn Plus Sandbox cũ được thanh toán sau Pro, giao dịch được ghi nhận nhưng quyền Pro và ngày hết hạn được giữ nguyên. Nút bị khóa trong lúc đang tạo đơn để tránh bấm chồng. Sau khi tạo đơn VNPay mới, giữ màn hình thanh toán trong app: app tự kiểm tra mỗi 5 giây (tối đa 15 phút) và hiện hộp thoại “Thanh toán thành công” khi server xác nhận đã trả tiền. Hộp thoại có số tiền, mã đơn, thông tin gói và nút Đóng; không lặp lại cho cùng đơn. Rời màn hình sẽ dừng tự kiểm tra. Bạn vẫn có thể bấm Kiểm tra thanh toán cho đơn hiện tại hoặc đơn lịch sử. Trang return trình duyệt không cấp gói; chỉ IPN hợp lệ hoặc truy vấn server có chữ ký và đúng số tiền mới xác nhận.
8. Thử thêm hủy thanh toán, kiểm tra lại, callback trùng và hết thời gian trả tiền. Đơn tồn tại khi mất mạng; kiểm tra lịch sử để đối chiếu các lần thử. Visa/QR vẫn giữ cơ chế dùng lại đơn đang chờ. Đơn checkout có thời hạn 15 phút.

Tài liệu: [Checkout và IPN](https://sandbox.vnpayment.vn/apis/docs/thanh-toan-pay/pay.html), [QueryDR](https://sandbox.vnpayment.vn/apis/docs/truy-van-hoan-tien/querydr%26refund.html).

Stripe/payOS cũ vẫn được giữ cho cấu hình riêng. Không chọn chúng cho buổi demo này. Không dùng key VNPAY production trong bản demo.

## 6. Kịch bản demo

1. Đăng nhập Google và trả lời hồ sơ thói quen, thử bỏ qua một phần.
2. Tạo thư mục bằng Thêm nhanh; mở thư mục, thêm các việc nhỏ, đổi thứ tự.
3. Bắt đầu tập trung, chuyển trang rồi quay lại; hoàn thành việc nhỏ; hoàn thành tất cả thì cha hoàn thành dù hạn đã qua.
4. Tạo lịch cố định, yêu cầu AI lập kế hoạch mới vào giờ trống. Bổ sung thông tin theo câu hỏi của AI.
5. Chọn việc chưa có giờ, xác nhận lưu → chỉ có task; việc có giờ → task và lịch. Lưu lại không nhân đôi. Thử trường hợp giờ vừa bị chiếm.
6. Thử bản sơ bộ: có thể chọn, bấm lưu sẽ hỏi xác nhận riêng; bấm Tiếp tục điều chỉnh không lưu.
7. Đồng bộ Google: tạo/sửa ở hai bên, đồng bộ; nếu hai bên cùng sửa thì timestamp mới hơn thắng. Bản cũ thiếu timestamp giữ cả hai để xử lý thay vì đoán.
8. Xóa lịch Google rồi đồng bộ: không xóa task; bản khôi phục lưu trong workspace memories `calendar_recovery:*`, xuất được qua JSON. Giao diện khôi phục lịch riêng chưa được bổ sung; hiện khôi phục từ backup hoặc thêm lại lịch từ công việc.
9. Thanh toán Sandbox nâng gói, kiểm tra quyền AI theo gói; đối chiếu lịch sử giao dịch.
10. Xuất JSON/CSV, xóa task vào Thùng rác rồi khôi phục.

## 7. Kiểm tra trước buổi demo

```bash
.venv/bin/python scripts/demo_check.py
.venv/bin/python scripts/run_qa.py --label demo-local
.venv/bin/python -m compileall -q core screens components utils server scripts main.py
```

Kiểm tra tự động không gọi Gemini, Google hay giao dịch thật. PASS cấu hình chỉ chứng minh có cấu hình, không phải kết nối thật.

Windows: chạy lại các lệnh trên và thử cửa sổ, bàn phím, file picker, micro/loa, thông báo khi app đóng, mở lại sau sleep. Không suy kết quả Windows từ Linux.

OCR cần cài chương trình Tesseract và gói ngôn ngữ, không chỉ thư viện pytesseract. Giọng nói cần quyền microphone/loa và thiết bị thật. Thông báo cần quyền của hệ điều hành.

## 8. Trạng thái cần kiểm chứng thêm

Chưa có kết quả dịch vụ thật cho đến khi nhập key, tạo OAuth/merchant và chạy kịch bản. Lịch Google lặp lại và lịch cả ngày nhiều ngày hiện được giữ lại với thông báo chưa hỗ trợ, không âm thầm chuyển đổi. Đồng bộ Calendar chỉ bao gồm lịch app tạo. Phiên tập trung chạy cục bộ không chuyển phiên đang chạy giữa hai thiết bị.

Bản demo này chạy từ mã nguồn qua Python. Bộ cài độc lập Windows/Linux và ký phát hành chưa được tạo/kiểm chứng. Không coi là bản phát hành thương mại.

## 9. Chuyển bản demo sang máy Windows

Chạy `python scripts/build_demo_bundle.py`, chép `dist/Doumar-demo-source.zip` sang máy đích, giải nén rồi thực hiện bước 1. ZIP chỉ chứa mã nguồn và tài liệu, không chứa khóa, database hoặc môi trường Python. Cấu hình `server/.env` riêng trên máy đích; không chép khóa vào nơi công khai.

## Cập nhật Cài đặt và Google Calendar

Cài đặt chỉ chứa thông báo và hoạt động nền của ứng dụng. Tài khoản chứa hồ sơ, đồng bộ tài khoản, Google Calendar và bảo mật. Panel Google tự tải trạng thái, khi liên kết chỉ hiện tài khoản/trạng thái tự đồng bộ/ngắt kết nối. Liên kết cũ chưa có email có nút Hiển thị tài khoản Google để cấp thêm quyền email; lịch và sync token được giữ nguyên. Sau khi xác nhận email, nút này cũng ẩn. Không đoán email Calendar từ tài khoản đăng nhập.

Liên kết cũ chỉ cấp quyền Calendar có thể không trả cả email lẫn mã danh tính. Khi đó không thể xác nhận lại an toàn chỉ từ email đăng nhập: cần ngắt và liên kết lại một lần để cấp openid/email. Lịch cũ trên Google không bị xóa; app không tự thay tài khoản.

## Chọn ngày giờ (28/11/2026)

Trong thêm/sửa công việc, hạn cha và hạn việc nhỏ mở bộ chọn ngày và đồng hồ 24 giờ, không cần gõ YYYY-MM-DD/HH:MM. Có nút bỏ hạn tùy chọn. Trang Lịch dùng cùng bộ chọn cho ngày, giờ bắt đầu/kết thúc và giờ của lịch đề xuất. Chọn ngày mới tự tải lịch ngày đó. Hạn chót vẫn tách biệt giờ thực hiện.

Kiểm chứng lượt cập nhật: 240/240 kiểm thử tự động; 45/45 native Linux, gồm mở/chọn/đóng DatePicker/TimePicker thật. Windows chưa kiểm chứng lượt này.

Sửa lỗi 28/11: Flet gửi ngày chọn qua UTC; bộ chọn hiện chuyển về múi giờ máy trước khi lấy phần ngày. Đã tái hiện và kiểm tra qua MessagePack của Flet các ngày 30/11, 01/12, 01/01 và 01/03 năm nhuận. 241/241 kiểm thử đạt. Ngày đã lưu sai trước bản sửa cần người dùng chọn lại; không tự cộng một ngày vào dữ liệu cũ.

## Lưu công việc và đưa sang Google Calendar (28/11/2026)

Form thêm/sửa có mục Lên lịch thực hiện. Khi bật, bắt buộc ngày thực hiện, giờ bắt đầu và kết thúc; báo lỗi ngay từng trường nếu thiếu, thời gian sai, trùng lịch hoặc vượt hạn chót. Hạn hoàn thành riêng vẫn tùy chọn và không tự biến thành lịch. Lưu công việc và khung giờ dùng một transaction, có kiểm tra revision; mở lại lưu không tạo trùng khung giờ. Chỉ sửa ghi chú giữ nguyên cả lịch qua đêm đã sửa từ Google.

Lưu thành công sẽ kích hoạt đồng bộ tài khoản; sau đó yêu cầu Google Calendar đồng bộ. Phản hồi phân biệt: chưa liên kết, chưa có giờ để gửi, đang đồng bộ, còn lỗi/xung đột và đã đồng bộ. Tài khoản → Google Calendar hiển thị số lịch đã gửi/tổng số lịch thực hiện và số công việc chưa xếp giờ. Công việc cũ chỉ có hạn không được tự gán giờ; mở Sửa, bật Lên lịch thực hiện và xác nhận khung giờ.

Kiểm chứng: 257/257 kiểm thử tự động, gồm chuỗi task → snapshot → Google sync qua provider giả lập và kiểm tra không tạo sự kiện trùng; 49/49 native Linux. Chưa tạo thêm sự kiện kiểm thử vào tài khoản Google thật của người dùng trong lượt này. Windows chưa chạy lượt này.


## Tài khoản và nhắc gia hạn

Sau khi server xác nhận Plus/Pro còn hạn, Nâng cấp được ẩn khỏi thanh bên. Mở Tài khoản để xem tên hiển thị, gói đang hoạt động, ngày/giờ hết hạn theo múi giờ hồ sơ, Gia hạn và Kiểm tra gói. Khi không còn gói trả phí hiệu lực, Nâng cấp xuất hiện lại.

Trong khi app đang mở, quyền gói được kiểm tra lại khoảng mỗi phút. Khi còn tối đa 7 ngày, app nhắc gia hạn một lần cho mỗi tài khoản/gói/ngày hết hạn; dấu nhắc được lưu trong dữ liệu tài khoản để không lặp lại khi mở app. Gia hạn đổi ngày hết hạn sẽ tạo kỳ nhắc mới. App không tự thu tiền và không gửi thông báo khi app đã đóng.
