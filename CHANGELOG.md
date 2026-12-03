# Changelog

Notable changes to LanBridge. The project aims to keep `main` runnable: every
entry here was covered by the unittest suite at the time it landed.

## [Unreleased] - 2026-11-20

### Added

- `lanbridge plan --json` and `lanbridge gen --json` for scripts and editors.
- Dashboard: series legend, dashed upload curve, persisted traffic window,
  favicon, `theme-color` that follows the palette, skip link, `aria-current`
  on the navigation rail, live-rate description for screen readers.
- `/api/health` now reports version, interpreter, platform, pid and uptime;
  `HEAD` is answered on health and static routes.
- A stdlib `unittest` suite (`tests/`) covering settings, doctor rules, the
  link-state honesty rule, the HTTP surface and the snapshot cache.
- GitHub Actions workflow running the suite on Python 3.9, 3.12 and 3.14
  (Linux) and 3.12 (Windows), plus a `doctor` smoke test.
- `docs/API.md` and a Windows-only lab walkthrough in `docs/RUNBOOK.md`.

### Changed

- `snapshot()` probes run in parallel, are cached for two seconds and are
  shared between concurrent requests; `doctor` reuses the dashboard's snapshot
  instead of shelling out again.
- Static assets are revalidated with `Last-Modified` (304 on repeat loads);
  API responses stay `no-store`.
- Every response carries a strict CSP, `X-Frame-Options: DENY` and
  `Cross-Origin-Opener-Policy: same-origin`.

### Fixed

- A malformed value in `lanbridge.toml` raised a traceback; it now raises
  `ConfigError`, which the CLI prints and exits 2 on, and the dashboard
  returns as HTTP 422 without touching the saved file.
- `doctor` rejected Python 3.9/3.10 even though `tomli` provides TOML parsing
  there; it now reports the backend actually in use.
- The chart's gradient stops read `var()` inside SVG presentation attributes,
  which browsers do not resolve; they are styled from CSS instead.
- The hero button could change width between "Connect" and "Check
  connection"; it keeps a fixed minimum width.

## [0.1.0]

- Initial release: `doctor`, `plan`, `gen` for SoftEther, OpenVPN and
  WireGuard+VXLAN, `status`, `init`, and the loopback dashboard.
