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

- `src/aps_log_analyzer/`: mã nguồn (`io`, `model` là lớp dữ liệu; `ui` là giao diện PySide6)
- `config/`: bảng mã lỗi, đơn vị, ngưỡng (sửa được mà không cần build lại)
- `samples/`: file log mẫu dùng cho kiểm thử
- `tests/`: kiểm thử pytest
- `tools/`: script phụ trợ (trích bảng mã từ PDF, đóng gói `.exe`)
