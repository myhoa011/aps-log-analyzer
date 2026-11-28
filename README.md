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

## Kiểm tra lớp dữ liệu bằng dòng lệnh

```bash
python -m aps_log_analyzer.cli summary samples
python -m aps_log_analyzer.cli events samples --start "2026-08-11 13:29" --end "2026-08-11 13:35"
python -m aps_log_analyzer.cli thresholds samples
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
- `tools/`: script phụ trợ, chạy một lần
