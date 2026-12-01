"""Command-line checks of the data layer (no UI).

    python -m aps_log_analyzer.app.cli summary samples
    python -m aps_log_analyzer.app.cli events samples --serial APS-000346 --from 2026-08-11 --to 2026-08-11
    python -m aps_log_analyzer.app.cli events samples --start "2026-08-11 13:29" --end "2026-08-11 13:31"
    python -m aps_log_analyzer.app.cli thresholds samples
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import date

import pandas as pd

from aps_log_analyzer.analysis.events import events_for_device
from aps_log_analyzer.analysis.violations import violations
from aps_log_analyzer.data.filenames import devices, scan_folder, select
from aps_log_analyzer.data.store import DataStore
from aps_log_analyzer.domain.codes import CodeBook
from aps_log_analyzer.domain.thresholds import load_thresholds


def _load(args) -> tuple[DataStore, str]:
    files, unknown = scan_folder(args.folder)
    devs = devices(files)
    if not devs:
        sys.exit(f"No log files with a recognised name in {args.folder}")
    serial = args.serial or next(iter(devs))
    if serial not in devs:
        sys.exit(f"No device {serial}. Available: {', '.join(devs)}")
    days = devs[serial]
    first = date.fromisoformat(args.date_from) if args.date_from else days[0]
    last = date.fromisoformat(args.date_to) if args.date_to else days[-1]
    chosen = select(files, serial, first, last)
    store = DataStore()
    t0 = time.perf_counter()
    store.load(chosen, progress=lambda i, n, f: print(f"  [{i}/{n}] {f.path.name}", file=sys.stderr))
    print(f"Device {serial}, {first} -> {last}: {len(chosen)} files, "
          f"read {store.read_total:,} rows, rejected {store.rejected_total:,} rows, "
          f"{time.perf_counter() - t0:.1f} s", file=sys.stderr)
    if unknown:
        print(f"Skipped {len(unknown)} .csv files with unrecognised names", file=sys.stderr)
    return store, serial


def cmd_summary(args) -> None:
    store, serial = _load(args)
    for r in store.reports:
        if r.parsed is None:
            print(f"{r.info.path.name}: ERROR {r.error}")
            continue
        p = r.parsed
        print(f"{r.info.path.name}: encoding {p.encoding}, {p.data_lines:,} data lines, "
              f"read {p.read_total:,}, rejected {len(p.rejected):,}")
        for reason, n in p.rejected_by_reason().items():
            print(f"    rejected {n:,}: {reason}")
        for w in p.warnings:
            print(f"    warning: {w}")
    rows = [(lt, sy, len(store.table(serial, lt, sy)))
            for lt in store.log_types(serial) for sy in store.systems(serial, lt)]
    print(pd.DataFrame(rows, columns=["Log Type", "System", "Rows"]).to_string(index=False))


def cmd_events(args) -> None:
    store, serial = _load(args)
    ev = events_for_device(store, serial, CodeBook.load())
    if args.start:
        ev = ev[ev["time"] >= pd.Timestamp(args.start)]
    if args.end:
        ev = ev[ev["time"] <= pd.Timestamp(args.end)]
    if args.kind:
        ev = ev[ev["kind"].isin(args.kind)]
    if args.system:
        ev = ev[ev["system"].isin(args.system)]
    with pd.option_context("display.max_rows", None, "display.width", 200, "display.max_colwidth", 80):
        print(ev.assign(time=ev["time"].dt.strftime("%Y-%m-%d %H:%M:%S.%f").str[:-3]).to_string(index=False))
    print(f"\n{len(ev):,} events", file=sys.stderr)


def cmd_thresholds(args) -> None:
    store, serial = _load(args)
    for thr in load_thresholds():
        types = [thr.log_type] if thr.log_type else store.log_types(serial)
        for lt in types:
            for sy in store.systems(serial, lt):
                v = violations(store.table(serial, lt, sy), thr)
                print(f"{lt} | {sy} | {thr.parameter} {thr.op} {thr.value:g} "
                      f"(lasting >= {thr.min_duration_s:g} s): {len(v)} violating segments")
                if len(v):
                    print(v.to_string(index=False))


def main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="aps_log_analyzer.app.cli", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("summary", cmd_summary), ("events", cmd_events), ("thresholds", cmd_thresholds)):
        p = sub.add_parser(name)
        p.add_argument("folder")
        p.add_argument("--serial")
        p.add_argument("--from", dest="date_from", help="YYYY-MM-DD")
        p.add_argument("--to", dest="date_to", help="YYYY-MM-DD")
        p.set_defaults(fn=fn)
        if name == "events":
            p.add_argument("--start", help="Start time, e.g. '2026-08-11 13:29'")
            p.add_argument("--end", help="End time")
            p.add_argument("--kind", nargs="+", choices=["Trạng thái", "Lỗi", "Cảnh báo"])
            p.add_argument("--system", nargs="+", help="E.g. APS 'APU 1'")
    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
