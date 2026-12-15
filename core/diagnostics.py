"""Read-only diagnostics for the local SENTINEL installation."""
from contextlib import closing
import importlib.metadata
import platform
import sqlite3
import sys
from pathlib import Path
import psutil
from .database import DB_PATH

def run_diagnostics():
    checks = []
    checks.append(("Python", sys.version.split()[0], "PASS" if sys.version_info >= (3, 8) else "WARN"))
    checks.append(("Operating system", f"{platform.system()} {platform.release()}", "INFO"))
    for package in ("customtkinter", "psutil"):
        try:
            version = importlib.metadata.version(package)
            checks.append((package, version, "PASS"))
        except importlib.metadata.PackageNotFoundError:
            checks.append((package, "Not installed", "FAIL"))
    try:
        usage = psutil.disk_usage(str(Path.home()))
        checks.append(("Disk availability", f"{usage.free / (1024 ** 3):.1f} GB free", "PASS" if usage.free > 512 * 1024 * 1024 else "WARN"))
    except Exception as exc:
        checks.append(("Disk availability", str(exc), "WARN"))
    db_path = Path(DB_PATH)
    if db_path.exists():
        try:
            with closing(sqlite3.connect(str(db_path), timeout=5)) as con:
                result = con.execute("PRAGMA integrity_check").fetchone()[0]
            checks.append(("SQLite database", f"{db_path.name}: {result}", "PASS" if result == "ok" else "FAIL"))
        except Exception as exc:
            checks.append(("SQLite database", str(exc), "FAIL"))
    else:
        checks.append(("SQLite database", "Database not created yet", "WARN"))
    try:
        checks.append(("CPU cores", str(psutil.cpu_count(logical=True) or "Unknown"), "INFO"))
        checks.append(("Memory", f"{psutil.virtual_memory().total / (1024 ** 3):.1f} GB", "INFO"))
    except Exception as exc:
        checks.append(("Hardware summary", str(exc), "WARN"))
    return checks
