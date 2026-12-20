# Giám sát sân cầu – AI cho camera EZVIZ

Phần mềm chạy trên máy tính tại sân, đọc hình trực tiếp từ camera EZVIZ trong mạng nội bộ và dùng AI để:

- **Báo có người** trong vùng bạn tự vẽ (từng sân, kho, quầy…), gửi về Telegram kèm ảnh. Có thể đặt giờ báo, ví dụ chỉ báo từ 22:00 đến 06:00.
- **Đếm xe máy ra vào** qua một vạch ảo kẻ ở cổng, thống kê theo giờ, theo ngày, kèm số xe còn trong bãi.
- **Báo camera mất hình** khi một camera không có hình quá 2 phút.
- **Trả lời lệnh trên Telegram:** `/trangthai`, `/xe`, `/anh <camera>`.

Không mất phí: AI chạy ngay trên máy (mô hình mã nguồn mở YOLO), không gửi hình lên dịch vụ nào, không cần gói đám mây của EZVIZ.

---

## 1. Chuẩn bị camera (bật RTSP)

Làm cho **từng camera** trong app EZVIZ trên điện thoại:

1. Chọn camera → ⚙️ **Cài đặt**.
2. Tắt **Mã hoá hình ảnh / Video encryption**. Nếu còn bật, RTSP sẽ không xem được.
3. Vào **Thông tin thiết bị** hoặc **Mạng / LAN Live View** và bật **RTSP**. Tên mục khác nhau tuỳ dòng máy, có máy không cần bật.
4. Ghi lại **địa chỉ IP** của camera, ví dụ `192.168.1.25`. Nên đặt IP cố định cho camera trong modem để IP không bị đổi.
5. Ghi lại **mã xác minh**: 6 chữ in hoa trên tem dưới đáy camera.

Địa chỉ RTSP của camera có dạng:

```
rtsp://admin:MÃ_XÁC_MINH@IP_CAMERA:554/h264/ch1/main/av_stream
```

> Mẹo: kiểm tra địa chỉ bằng VLC (Media → Open Network Stream). Nếu VLC xem được thì phần mềm cũng xem được.
> Máy yếu có thể dùng luồng phụ `.../h264/ch1/sub/av_stream` để nhẹ hơn.

## 2. Cài đặt trên máy tính tại sân (Windows)

1. Trên trang GitHub này, bấm **Code → Download ZIP**, rồi giải nén ra một thư mục, ví dụ `C:\giam-sat`.
2. Nhấp đúp **`cai-dat.bat`**. Lần đầu phần mềm tải khoảng 1 GB thư viện, mất 5–15 phút.
   - Nếu máy chưa có Python, file sẽ tự cài Python. Khi cài xong, chạy lại `cai-dat.bat` một lần nữa.
3. Nhấp đúp **`chay.bat`**. Trình duyệt sẽ tự mở trang cấu hình http://127.0.0.1:8080
4. (Tuỳ chọn) Nhấp đúp **`tu-khoi-dong.bat`** để phần mềm tự chạy mỗi khi bật máy.

Phần mềm chạy song song với EZVIZ Studio, hai bên không ảnh hưởng nhau.

## 3. Cấu hình trên trang web

**Cài đặt → Telegram**

1. Trong Telegram, nhắn cho **@BotFather** và gõ `/newbot` để tạo bot, rồi chép **token** dán vào trang cấu hình và bấm Lưu.
2. Mở bot vừa tạo và bấm **Start**. Bot sẽ trả lời **mã chat**. Dán mã này vào ô "Mã chat" và bấm Lưu.
3. Muốn cả nhóm cùng nhận báo: thêm bot vào nhóm, gõ `/id` trong nhóm, rồi thêm mã nhóm vào ô "Mã chat", cách nhau bằng dấu phẩy.

**Camera & vùng**

1. Thêm camera: điền tên và địa chỉ RTSP. Camera nhìn cổng xe nên đặt **5 khung/giây**.
2. Chọn camera, rồi:
   - **Vẽ vùng giám sát:** bấm lần lượt các góc của vùng, xong bấm "✓ Xong vùng". Chọn loại cần đếm (người, xe máy…), có gửi báo hay không, thời gian nhắc lại và khung giờ báo.
   - **Kẻ vạch đếm xe:** bấm 2 điểm để kẻ vạch **ngang qua lối xe đi**. Xe đi theo chiều **mũi tên** được tính là **VÀO**. Nếu bị ngược chiều thì bấm "⇄ Đảo chiều".
3. Bấm **💾 Lưu vùng & vạch**. Hệ thống áp dụng ngay, không cần khởi động lại.

**Tổng quan** cho xem hình trực tiếp đã có khung AI, số người trong từng vùng và số xe vào/ra.
**Thống kê** cho xem biểu đồ xe theo giờ và danh sách cảnh báo kèm ảnh.

## 4. Lệnh Telegram

| Lệnh | Ý nghĩa |
|---|---|
| `/trangthai` | Camera nào có hình, mỗi vùng đang có bao nhiêu người |
| `/xe` | Số xe vào/ra hôm nay, số xe còn trong bãi |
| `/anh cong` | Chụp ảnh hiện tại của camera có mã `cong` |
| `/id` | Xem mã chat |

Bot chỉ trả lời những mã chat đã thêm trong phần Cài đặt.

## 5. Xem từ điện thoại trong wifi của sân (tuỳ chọn)

Mở file `cau-hinh.yaml`, sửa `host: 0.0.0.0` và **đặt `password`**, rồi chạy lại `chay.bat`. Khi đó vào được trang cấu hình bằng `http://IP-máy-tính:8080`. Lúc đăng nhập, tên gõ gì cũng được, mật khẩu là giá trị vừa đặt.

> ⚠️ Không mở trang này khi chưa đặt mật khẩu, vì khách dùng chung wifi sân sẽ xem được camera.

## Lưu ý bảo mật

- `cau-hinh.yaml` chứa mã xác minh camera và token Telegram. File này **chỉ nằm trên máy tại sân** và đã được loại khỏi Git, **đừng đưa nó lên GitHub**. Repo này đang để công khai.
- Ảnh cảnh báo, thống kê và nhật ký nằm trong thư mục `du-lieu/` trên máy.

## Sức chịu tải

AI chạy lần lượt từng camera. Một máy Core i5 đời 8 trở lên chạy thoải mái khoảng 4 camera ở 2–5 khung/giây. Nếu thấy chậm, thử lần lượt các cách sau:
- giảm "Kích thước ảnh AI" xuống 480;
- giảm khung/giây của camera chỉ báo người xuống 1–2;
- dùng luồng phụ (`sub`) của camera.

## Cấu trúc

```
giamsat/
  camera.py     đọc RTSP, tự kết nối lại khi rớt
  phantich.py   AI nhận diện + theo dõi, vùng, vạch đếm, cảnh báo
  hinhhoc.py    điểm trong vùng, cắt vạch
  telegram.py   gửi báo, nhận lệnh
  csdl.py       SQLite lưu lượt xe, cảnh báo
  web.py        trang cấu hình
tests/          kiểm thử logic
```
