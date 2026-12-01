# Sample logs

The sample logs are real device data and are **not committed** (see `.gitignore`).

To run the full test suite locally, put these two SINACON PV log files here:

- `APS-000346_20260810_000000.csv` (10/08/2026, normal day)
- `APS-000346_20260811_000000.csv` (11/08/2026, fault at 13:29:32)

Without them, the tests that need real data are skipped and the packaged self-test
(`APSLogAnalyzer.exe --smoke samples`) only checks that the app starts. This is what happens on
GitHub Actions.
