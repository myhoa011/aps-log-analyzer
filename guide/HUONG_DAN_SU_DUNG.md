# Hướng dẫn sử dụng APS Log Analyzer

Phiên bản: 0.2.0

App dùng để xem log CSV của inverter Siemens SINACON PV: danh sách lỗi, cảnh báo, trạng thái; biểu đồ thông số theo thời gian; so sánh các APU với nhau và so sánh các ngày. App chỉ hiển thị dữ liệu, việc kết luận nguyên nhân là của người xem.

## 1. Mở app

1. Giải nén file `APSLogAnalyzer-<phiên bản>-win64.zip` vào một folder bất kỳ, ví dụ `D:\APSLogAnalyzer`.
2. Chạy `APSLogAnalyzer.exe` trong folder đó. Không cần cài Python, không cần Internet.
3. Lần đầu, Windows có thể hiện "Windows protected your PC" (vì file chưa có chữ ký số): bấm **More info** → **Run anyway**.

Không xóa folder `_internal` nằm cạnh file `.exe`.

### Cập nhật

Khi máy có Internet, mỗi lần mở app, app tự kiểm tra bản mới. Có bản mới thì app hiện thông báo kèm nội dung thay đổi:

- **Cập nhật ngay:** app tải bản mới, tự đóng, thay file rồi tự mở lại sau vài giây. Ngưỡng đã cài vẫn giữ nguyên.
- **Để sau:** lần mở app sau sẽ hỏi lại.
- **Bỏ qua bản này:** không hỏi lại cho bản này nữa.

Muốn kiểm tra ngay, bấm **Kiểm tra cập nhật** ở góc dưới thanh bên trái. Không có Internet thì app bỏ qua, vẫn dùng bình thường.

## 2. Nạp dữ liệu

![Chọn folder](img/1-chon-folder.png)

1. Bấm **Chọn folder log** và chọn folder chứa các file `SốSerial_YYYYMMDD_hhmmss.csv`. App tìm cả trong các folder con.
2. Chọn thiết bị ở khung bên trái, chọn **Từ ngày / Đến ngày** (nên xem 3–5 ngày một lần), bấm **Nạp dữ liệu**.

![Chọn thiết bị và ngày](img/2-chon-thiet-bi.png)

- File có tên không đúng mẫu: dùng nút **Mở file lẻ** để chọn trực tiếp từng file.
- Nạp xong, app mở trang **Sự kiện**. Muốn xem thiết bị hoặc ngày khác, bấm **Đổi dữ liệu** ở dưới cùng thanh bên trái. Trang nạp có bảng **Chi tiết từng file** cho biết số dòng đọc được và số dòng bị loại (nếu có).

## 3. Sự kiện

![Sự kiện](img/3-su-kien.png)

Mỗi dòng là một lần mã lỗi, cảnh báo hoặc trạng thái thay đổi, kèm mô tả lấy từ sách hướng dẫn của Siemens.

- **Diễn biến:** *Xuất hiện* (mã mới có), *Hết* (mã đã mất, chữ xám), *Đổi* (đổi trạng thái), *Đang có / Ban đầu* (đã có sẵn khi file bắt đầu ghi).
- **Lọc:** gõ mã hoặc chữ trong ô tìm; chọn khoảng thời gian; bật/tắt các nút **Loại** và **System** (số trên nút là số sự kiện). **Ẩn tình trạng đầu file** bỏ các dòng *Đang có / Ban đầu*. **Xóa bộ lọc** đưa về như lúc đầu.
- **Nháy đúp** vào một dòng để mở biểu đồ quanh đúng thời điểm đó.
- **Xuất file:** lưu danh sách đang hiện ra Excel hoặc CSV.

## 4. Biểu đồ

![Biểu đồ](img/4-bieu-do.png)

- Chọn **Log Type**, bật/tắt **System** (mỗi APU một màu cố định), tích các **thông số** cần xem. Các khung dùng chung trục thời gian, tối đa 6 khung.
- Thông số cùng đại lượng vẽ chung một khung, ví dụ VL1N, VL2N, VL3N chung khung "Điện áp pha"; VL12, VL23, VL31 chung khung "Điện áp dây". Nhiều APU thì màu theo APU, kiểu nét theo pha (liền, gạch, chấm); chỉ một APU thì mỗi pha một màu.
- **Kéo** để dời, **lăn chuột** để phóng to / thu nhỏ, **rê chuột** để đọc giá trị của từng APU tại thời điểm đó (hiện trên tiêu đề khung).
- **Bỏ 18:00 – 06:00:** ẩn ban đêm để các ngày nằm liền nhau.
- **Vạch lỗi:** vạch đỏ đứt nét tại lúc xuất hiện lỗi. Vạch xanh đậm là thời điểm vừa chọn từ trang Sự kiện.
- **Đường ngưỡng:** đường ngang màu đỏ; các điểm vượt ngưỡng được đánh dấu. Bấm **Cài ngưỡng** để thêm, sửa, xóa ngưỡng.
- **Lưu ảnh PNG:** lưu các khung đang hiện thành ảnh, có dòng tiêu đề ghi thiết bị và khoảng thời gian, để chèn vào báo cáo.

### So sánh ngày

![So sánh ngày](img/5-so-sanh-ngay.png)

Bấm **So sánh ngày**, chọn một System, chọn **Ngày gốc** và các ngày cần so. Các ngày được vẽ chồng lên nhau theo giờ trong ngày (0–24 h).

## 5. Bảng dữ liệu

![Bảng dữ liệu](img/6-bang-du-lieu.png)

Dữ liệu gốc theo **Log Type** và **System**, lọc theo thời gian, bấm tiêu đề cột để sắp xếp. Rê chuột lên tiêu đề cột để xem tên đầy đủ của thông số. **Xuất file** lưu đúng phần đang hiện (khoảng thời gian và thứ tự sắp xếp) ra:

- **Excel (.xlsx):** số giữ nguyên như file gốc; có thêm sheet *Thông tin* ghi thiết bị, khoảng thời gian, file nguồn. Quá 1.048.576 dòng thì tự tách sang sheet tiếp theo.
- **CSV:** phân cách bằng dấu `;`, dấu thập phân là dấu chấm (giống file log gốc).

Sau khi lưu, hộp thông báo có nút **Mở file** và **Mở thư mục**.

## 6. Ngưỡng, bảng mã và dữ liệu của bạn

- **Ngưỡng:** thêm, sửa, xóa bằng nút **Cài ngưỡng** ở trang Biểu đồ. Ngưỡng được lưu trong `%LOCALAPPDATA%\APSLogAnalyzer\thresholds.json` (dán đường dẫn này vào thanh địa chỉ của File Explorer để mở folder), nên cập nhật app không làm mất ngưỡng.
- **Bảng mã, đơn vị, nhóm thông số** đi kèm app và được thay mới khi cập nhật. Mã chưa có trong bảng hiện là "Mã N (chưa có mô tả)".
- Muốn tự sửa bảng mã (`codes.json`) hoặc đơn vị và nhóm thông số (`parameters.json`) mà không chờ bản mới: chép file đó vào `%LOCALAPPDATA%\APSLogAnalyzer\`, sửa bằng Notepad (lưu dạng UTF-8). App sẽ dùng file này thay cho bản đi kèm; xóa file đi thì app quay lại dùng bản đi kèm. Nhờ người hỗ trợ gửi file gốc nếu cần.

## 7. Khi có lỗi

App ghi nhật ký vào `%LOCALAPPDATA%\APSLogAnalyzer\logs\app.log`. Khi báo lỗi, hãy gửi kèm file này và cho biết đang làm gì lúc gặp lỗi.

| Hiện tượng | Cách xử lý |
|---|---|
| Không lưu được file Excel | File đang mở trong Excel: đóng file rồi lưu lại, hoặc lưu tên khác |
| Không thấy thiết bị sau khi chọn folder | Kiểm tra tên file đúng mẫu `SốSerial_YYYYMMDD_hhmmss.csv`, hoặc dùng **Mở file lẻ** |
| Có dòng bị loại khi nạp | Xem cột *Chi tiết* trong bảng *Chi tiết từng file* ở trang Nạp dữ liệu |
| Báo "Cập nhật không thành công" | App vẫn giữ bản cũ. Thử lại sau, hoặc tải file zip mới trên trang phát hành và giải nén đè lên folder cũ |
