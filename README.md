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

## Cấu trúc

- `src/aps_log_analyzer/`: mã nguồn (`io`, `model` là lớp dữ liệu; `ui` là giao diện PySide6)
- `config/`: bảng mã lỗi, đơn vị, ngưỡng (sửa được mà không cần build lại)
- `samples/`: file log mẫu dùng cho kiểm thử
- `tests/`: kiểm thử pytest
- `tools/`: script phụ trợ, chạy một lần
