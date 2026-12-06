# Nhật ký thay đổi

Mỗi phiên bản có một mục, viết cho người dùng app. Khi phát hành, mục của phiên bản đó được dùng làm ghi chú
của GitHub Release và hiện trong hộp thoại "Có bản cập nhật" của app.

Định dạng theo [Keep a Changelog](https://keepachangelog.com/vi/1.1.0/), số phiên bản theo
[Semantic Versioning](https://semver.org/lang/vi/).

## [0.2.3] - 2026-12-06

### Thay đổi
- Số phần trăm trong hộp thoại tải bản cập nhật dễ đọc hơn: chữ trắng trên phần đã tải, chữ xanh trên phần còn trống.

## [0.2.2] - 2026-12-06

### Thay đổi
- Bản cài nhẹ hơn: file cập nhật từ khoảng 73 MB còn 54 MB, tải và cài nhanh hơn.
- Số phần trăm trên thanh tải file dễ đọc hơn: chữ trắng trên phần đã chạy, chữ xanh trên phần còn trống.

## [0.2.1] - 2026-12-02

### Thay đổi
- Bản thử chức năng tự cập nhật, không có thay đổi nào khác.

## [0.2.0] - 2026-12-01

### Thêm
- Tự cập nhật: khi có bản mới, app hiện thông báo; bấm **Cập nhật ngay** là app tự tải, cài và mở lại.
  Có nút **Kiểm tra cập nhật** ở thanh bên trái.
- Thông số cùng đại lượng vẽ chung một khung biểu đồ, ví dụ VL1N, VL2N, VL3N chung khung "Điện áp pha".
  Nhiều APU thì màu theo APU, kiểu nét theo pha; một APU thì mỗi pha một màu.

### Thay đổi
- Mở app chỉ hiện màn hình chọn folder log; nạp xong mới hiện các trang Sự kiện, Biểu đồ, Bảng dữ liệu.
- Thanh bên trái có khối "Đang xem" (thiết bị, khoảng thời gian) và nút **Đổi dữ liệu**.
- Ngưỡng đã cài được lưu trong `%LOCALAPPDATA%\APSLogAnalyzer`, nên cập nhật app không làm mất ngưỡng.
  Ngưỡng đã sửa ở bản 0.1.0 được tự chuyển sang.

### Sửa lỗi
- Nút System ở trang Biểu đồ bị mất chữ.
- Ô giờ trong bộ lọc thời gian thiếu lề trái.

## [0.1.0] - 2026-11-29

### Thêm
- Bản đầu tiên: nạp folder log, danh sách sự kiện có bộ lọc, biểu đồ theo thời gian và so sánh ngày,
  ngưỡng do người dùng cài, bảng dữ liệu gốc, xuất Excel / CSV / PNG.
