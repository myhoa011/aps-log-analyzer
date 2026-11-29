# APS Log Analyzer

Ứng dụng desktop Windows chạy offline, dùng để xem và so sánh log CSV của inverter Siemens SINACON PV (APS/APU).

## Cài đặt môi trường phát triển

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
```

## Chạy kiểm thử

```bash
pytest
```

## Chạy app

```bash
python -m aps_log_analyzer
```

Có thể truyền sẵn một folder log để mở nhanh khi thử: `python -m aps_log_analyzer samples`

## Đóng gói bản chạy cho Windows

```bash
python tools/build_exe.py
```

Tạo `dist/APSLogAnalyzer/` (PyInstaller dạng onedir, có `config/` cạnh file `.exe`) và `dist/APSLogAnalyzer-<phiên bản>-win64.zip`.
Script tự chạy `APSLogAnalyzer.exe --smoke samples` (nạp, vẽ, xuất XLSX/CSV/PNG rồi thoát) và dừng nếu không đạt.
Nếu có `docs/HUONG_DAN_SU_DUNG.pdf` thì chép kèm vào bản phát hành.

Nhật ký lỗi của app: `%LOCALAPPDATA%\APSLogAnalyzer\logs\app.log`.

## Kiểm tra lớp dữ liệu bằng dòng lệnh

```bash
python -m aps_log_analyzer.app.cli summary samples
python -m aps_log_analyzer.app.cli events samples --start "2026-08-11 13:29" --end "2026-08-11 13:35"
python -m aps_log_analyzer.app.cli thresholds samples
```

## Cập nhật bảng mã từ sách hướng dẫn

```bash
python tools/extract_codes.py "đường-dẫn/SINACON_PV_Operating_Instructions.pdf"
```

Sau khi chạy, soát lại `config/codes.json` với PDF. Mã không có trong bảng sẽ hiện "Mã N (chưa có mô tả)".

## Cấu trúc

```
src/aps_log_analyzer/
  config.py      đường dẫn folder config/, đọc file JSON
  data/          đọc log: tên file, bộ đọc CSV, kho dữ liệu (DataStore)
  domain/        kiến thức thiết bị lấy từ config/: bảng mã, đơn vị, ngưỡng
  analysis/      tính toán: sự kiện, vi phạm ngưỡng, dữ liệu vẽ, trục 'chỉ ban ngày'
  export/        ghi CSV / XLSX, đặt tên file
  viewmodels/    logic từng màn hình (lọc, đếm, dữ liệu từng khung biểu đồ…), không dùng Qt
  ui/            giao diện PySide6
    main_window.py
    theme/       màu, QSS, icon
    common/      widget dùng chung, model bảng, bộ lọc thời gian, luồng nền, hộp thoại lưu file
    pages/       các trang: Nạp dữ liệu, Sự kiện, Bảng dữ liệu, hộp thoại ngưỡng, chart/ (Biểu đồ)
  app/           khởi động app, nhật ký lỗi, tự kiểm tra (--smoke), dòng lệnh (cli)
```

Hướng phụ thuộc: `app → ui → viewmodels → analysis / export → domain → data → config`.
Tầng trên được import tầng dưới, không ngược lại; các tầng dưới `ui` không dùng Qt.
`tests/test_architecture.py` kiểm tra hai quy tắc này.

Mỗi trang giao diện chỉ dựng widget, đọc lựa chọn của người dùng, gọi view model rồi hiện kết quả.
Muốn sửa cách lọc hay cách tính thì sửa ở `viewmodels/` và test bằng pytest thuần (`tests/viewmodels/`).

Các folder khác:

- `config/`: bảng mã lỗi, đơn vị, ngưỡng (sửa được mà không cần build lại)
- `samples/`: file log mẫu dùng cho kiểm thử
- `tests/`: kiểm thử pytest, chia folder giống `src/` (`tests/ui/` chạy Qt ở chế độ offscreen)
- `tools/`: script phụ trợ (trích bảng mã từ PDF, đóng gói `.exe`)
