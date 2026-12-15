# PROJECT SENTINEL PRO

A lightweight, read-only desktop network and system intelligence monitoring application for the local computer.

SENTINEL PRO consolidates live traffic monitoring, local OS connection inspection, DNS resolution, interface details, persistent SQLite telemetry, trend analysis, event correlation, and report archiving into a dark-themed desktop interface built with Python, `customtkinter`, and `psutil`.

## Features

- **Command Centre:** Live CPU, memory, system-disk, and event-count cards; configurable resource notice threshold (`70%`–`95%`); and one-click security report generation.
- **Overview:** Real-time download/upload speed cards, session byte totals, and a live traffic chart.
- **Connections:** Searchable, dark-themed table of the local computer's active `inet` connections (`protocol`, `local`, `remote`, `status`, `pid`, `process`) with asynchronous manual and automatic refresh.
- **DNS Explorer:** Asynchronous hostname lookup using the operating system's configured DNS resolver.
- **Interfaces:** Per-interface status cards (`UP`/`DOWN`, IPv4, IPv6, MAC, link speed, and MTU).
- **Event History:** Searchable SQLite-backed event log with refresh and UTF-8 CSV export.
- **Security Intelligence:** Local resource health summary and non-duplicate connection-change / resource-threshold notice feed powered by `ConnectionChangeTracker`.
- **Intelligence Engine:** Asynchronous 24-hour CPU, memory, disk, and network traffic analysis with prior equal-duration window comparisons, ±120-second temporal event correlation, and exportable intelligence reports.
- **Report Archive:** Dark-themed report browser for locally archived `.txt` and `.csv` reports (`sentinel_reports/`).
- **Diagnostics:** Read-only environment, dependency, disk space, hardware, and SQLite `PRAGMA integrity_check` verification.
- **Keyboard Shortcuts:** `Ctrl+1`–`Ctrl+0` to switch tabs, `F5` or `Ctrl+R` to refresh.

## Screenshots

*Screenshots are not yet included in this repository. Screenshots of the main dashboard, Connections, Event History, Security Intelligence, and Intelligence Engine tabs can be added here after capturing them from a live run.*

## Requirements

- **Python:** 3.8 or newer
- **Packages** (see `requirements.txt`):
  - `customtkinter==5.2.2`
  - `psutil==6.1.1`
- **OS GUI support:** Tkinter / Tcl-Tk (included with standard Windows Python installers; on Debian/Ubuntu Linux, install `python3-tk` if missing).

## Installation

From the repository root:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If Windows PowerShell blocks virtual-environment activation, allow activation for the current PowerShell session:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

On macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Launch

Start the desktop application:

```powershell
python main.py
```

## Testing

Compile-check all Python files and run the integration test suite:

```powershell
python -m py_compile main.py core\*.py ui\*.py tests\*.py
python -m unittest discover -s tests -v
```

All tests run against isolated temporary files and temporary SQLite databases; they do not modify `sentinel.db` or `sentinel_settings.json`.

## Upgrade and Data Preservation

1. Back up your existing `sentinel.db` and `sentinel_settings.json` before upgrading.
2. Copy them into the new release folder before first launch to retain prior events, performance history, traffic history, and threshold settings.
3. The `events`, `performance_samples`, and `traffic_samples` tables are created with `CREATE TABLE IF NOT EXISTS`, preserving Phase 6+ event records.

## Privacy and Security Limitations

- **Local-only:** SENTINEL stores events, samples, settings, and archived reports locally on your computer. It does not upload telemetry, scan other devices on the network, or modify firewall/network rules.
- **Permissions:** Some OS connection process names may require elevated privileges depending on your operating system (`Access denied` warnings are handled gracefully without crashing).
- **Educational monitoring tool:** SENTINEL is **not** antivirus software and **not** an intrusion detection/prevention system. Resource spikes, connection changes, and ±120-second event correlations are observational context only and require human interpretation—they do not prove causation or malicious activity.

## Project Layout

```text
PROJECT_SENTINEL_PHASE8_FINAL/
├── main.py
├── requirements.txt
├── README.md
├── LICENSE
├── CONTRIBUTING.md
├── .gitignore
├── .github/
│   └── ISSUE_TEMPLATE/
│       └── bug_report.md
├── core/
├── ui/
└── tests/
    └── test_intelligence.py
```

## Contributing

Contributions and bug reports are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening an issue or submitting a pull request.

## License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.
