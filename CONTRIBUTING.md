# Contributing to PROJECT SENTINEL PRO

Thank you for your interest in contributing to **PROJECT SENTINEL PRO**!

This project is an educational, local-only, read-only network and system monitoring application written in Python using `customtkinter`, `tkinter`/`ttk`, `psutil`, and `sqlite3`.

## Scope & Principles

Before proposing changes, please keep the project's core principles in mind:

- **Local-only and read-only:** SENTINEL must never scan remote devices, upload telemetry, or modify system/network configurations.
- **Python 3.8+ compatibility:** Avoid syntax or standard library features introduced after Python 3.8 (for example, `match`/`case`, `X | Y` type unions, or `bisect(..., key=...)`).
- **Minimal dependencies:** Keep external dependencies limited to `customtkinter` and `psutil` unless there is a strong, well-justified reason.
- **UI thread safety:** Perform blocking I/O or heavy calculations in `daemon=True` worker threads and update Tkinter widgets only on the main thread via `queue.Queue` and `after()`.
- **SQLite safety:** Always close SQLite connections cleanly (for example with `contextlib.closing`) and preserve existing user data tables (`events`, `performance_samples`, `traffic_samples`).

## Setting Up a Development Environment

1. Fork and clone the repository.
2. Create and activate a virtual environment:

   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```

3. Run syntax checks and the test suite before making changes:

   ```powershell
   python -m py_compile main.py core\*.py ui\*.py tests\*.py
   python -m unittest discover -s tests -v
   ```

## Making Changes

1. Create a focused feature or bugfix branch from `main`.
2. Keep changes scoped to the issue you are solving.
3. Add or update unit/integration tests in `tests/test_intelligence.py` (using `tempfile.TemporaryDirectory()` so `sentinel.db` is never touched).
4. Verify all Python files compile and the full `unittest` suite passes.
5. Never commit `sentinel.db`, `sentinel_settings.json`, `sentinel_reports/`, `backups/`, `.venv/`, or `__pycache__/`.

## Reporting Bugs

If you encounter a bug, please open a GitHub issue using the **Bug Report** template and include:

- A clear summary of the problem and expected behavior
- Exact steps to reproduce
- Your OS version, Python version (`python --version`), and installed package versions (`customtkinter`, `psutil`)
- Any traceback, error message, or relevant output from the **Diagnostics** tab (without sharing sensitive personal information)
