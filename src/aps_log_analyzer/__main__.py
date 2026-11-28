"""Điểm khởi chạy app. Giao diện được thêm ở giai đoạn 2."""

from aps_log_analyzer import __version__


def main() -> None:
    print(f"APS Log Analyzer {__version__}")


if __name__ == "__main__":
    main()
