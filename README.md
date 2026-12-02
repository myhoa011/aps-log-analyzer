# APS Log Analyzer

Desktop app to view, chart and compare inverter log files. It lists errors, warnings and state changes, plots
parameters over time, compares inverter units (APU) with each other and days with days, and exports tables and
charts. The app only shows the data; the engineer draws the conclusions. The user interface is in Vietnamese.

## Features

- Load a folder of `Serial_YYYYMMDD_hhmmss.csv` logs, pick a device and a day range; every rejected line is
  counted with a reason.
- Event timeline built from the `Stat Trig` logs (errors / warnings appearing and clearing, OpState changes),
  with code descriptions from the vendor manual.
- Charts: stacked panels on a shared time axis, same-quantity parameters in one panel (e.g. VL1N/VL2N/VL3N),
  hide 18:00–06:00, day-over-day comparison, user thresholds with violation markers.
- Raw data table by Log Type and System; export to XLSX / CSV and charts to PNG.
- Packaged as a self-contained folder (PyInstaller); updates itself from GitHub Releases.

## Log format

The app reads the CSV log files written by Siemens SINACON PV inverters (central unit APS, units APU 1–6):
`;`-separated, one schema line per log type, error / warning / state codes as documented in the vendor's
operating instructions. This is an independent personal project, not affiliated with or endorsed by Siemens.

## Development

Requires Python 3.11+ on Windows.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]" -c constraints.txt
```

Run the app (optionally with a log folder preselected):

```bash
python -m aps_log_analyzer
python -m aps_log_analyzer samples
```

Run the checks:

```bash
ruff check src tests tools
pytest
```

UI tests run Qt offscreen. `tests/test_architecture.py` enforces the layer rules below.
The sample logs are real device data and are not in git; tests that need them are skipped unless
the two files listed in `samples/README.md` are present.

Command-line checks of the data layer:

```bash
python -m aps_log_analyzer.app.cli summary samples
python -m aps_log_analyzer.app.cli events samples --start "2026-08-11 13:29" --end "2026-08-11 13:35"
python -m aps_log_analyzer.app.cli thresholds samples
```

## Project structure

```
src/aps_log_analyzer/
  config.py      where files live: shipped resources, user folder, overrides
  resources/     shipped data: code tables, parameter units/groups, default thresholds, update source
  data/          log reading: file names, CSV reader, DataStore
  domain/        device knowledge from resources/: code tables, units and parameter groups, thresholds
  analysis/      events, threshold violations, plot series, daytime-only axis
  export/        CSV / XLSX writers, file names
  update/        auto-update from GitHub Releases (check, download, verify, replace files)
  viewmodels/    per-screen state and logic (filtering, chart panels…), no Qt
  ui/            PySide6 interface: main_window, theme/, common/ (shared widgets), pages/
  app/           startup, error log, packaged self-test (--smoke), CLI
guide/           Vietnamese user guide (Markdown, screenshots, PDF shipped with the app)
CHANGELOG.md     Vietnamese release notes, one section per version (used for GitHub Releases)
samples/         real sample logs for the tests (local only, not in git)
tests/           pytest suite, mirroring src/
tools/           build the app and the guide, guide screenshots, release notes, code-table extraction
```

### Shipped data and user data

- Shipped data lives in the package (`src/aps_log_analyzer/resources/`) and is replaced by every update.
- User data lives in `%LOCALAPPDATA%\APSLogAnalyzer\` and an update never touches it: thresholds saved from
  the app (`thresholds.json`), `logs/app.log`, downloaded updates (`update/`).
- A resource file copied into the user folder (e.g. `codes.json`) overrides the shipped one, so tables can be
  edited without rebuilding. Delete the copy to go back to the shipped version.
- Thresholds edited in version 0.1.0 (stored in `config/` next to the exe) are moved to the user folder.

Dependency direction: `app → ui → viewmodels → analysis / export / update → domain → data → config`.
A layer may import only the layers below it, and the layers below `ui` never import Qt, so the logic is
testable with plain pytest. UI pages only build widgets, read the user's selection, call a view model and
show the result.

Code, comments, logs and commit messages are in English; only text shown in the UI is Vietnamese.

## Building the Windows app

```bash
python tools/build_exe.py
```

Produces `dist/APSLogAnalyzer/` (PyInstaller onedir, with the user guide PDF next to `APSLogAnalyzer.exe`) and
`dist/APSLogAnalyzer-<version>-win64.zip`. The script then runs the built exe with `--smoke samples`
(load, plot, export XLSX/CSV/PNG, exit) and stops if that fails. Without sample logs (e.g. on GitHub Actions)
the self-test only checks that the app starts and finds its config, icons and export libraries.

The app writes its log to `%LOCALAPPDATA%\APSLogAnalyzer\logs\app.log`.

## Releasing and auto-update

The version lives in one place: `__version__` in `src/aps_log_analyzer/__init__.py`.

To publish a release:

1. Bump `__version__` (e.g. `0.2.0` → `0.3.0`).
2. Add a `## [0.3.0] - <date>` section to `CHANGELOG.md`: short notes for the app's users, in Vietnamese
   (they appear in the app's update dialog). `tests/test_changelog.py` fails until the section exists.
3. Commit and push to `main`.

The GitHub Actions workflow (`.github/workflows/release.yml`) tests every push. When `__version__` has no
`v<version>` tag yet, it also builds the app on Windows, creates the tag and publishes a GitHub Release with
`APSLogAnalyzer-<version>-win64.zip`; the release notes are that version's `CHANGELOG.md` section
(`tools/release_notes.py`), and the release is refused if the section is missing.

Installed apps check the latest release of the repository named in `resources/update.json` a few seconds after
startup (silently skipped without Internet) and offer **Cập nhật ngay** (update now). The update is downloaded to
`%LOCALAPPDATA%\APSLogAnalyzer\update`, verified against the SHA-256 digest GitHub reports for the asset,
and then the new version replaces the installed files after the running app exits and restarts the app
(user data is outside the install folder). If copying fails, the old version is restored. The repository
must be public so the app can read releases without a token. Versions before 0.2.0 have no updater and must
be replaced manually once.

## User guide

`guide/HUONG_DAN_SU_DUNG.md` is the Vietnamese user guide; its PDF is committed and shipped with the app.
After UI changes:

```bash
python tools/guide_screenshots.py   # needs the sample logs
python tools/build_guide.py         # Markdown -> PDF with headless Chrome or Edge
```

## Updating the code tables from the manual

```bash
python tools/extract_codes.py "path/to/operating_instructions.pdf"
```

Review `src/aps_log_analyzer/resources/codes.json` against the PDF afterwards. Codes missing from the table are shown as
"Mã N (chưa có mô tả)" (no description yet).
