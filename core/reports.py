"""Local report archive helpers."""
from pathlib import Path
from datetime import datetime
import shutil

ARCHIVE_DIR = Path(__file__).resolve().parent.parent / "sentinel_reports"
REPORT_DIR = ARCHIVE_DIR


def archive_report(source_path):
    source = Path(source_path)
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = ARCHIVE_DIR / f"SENTINEL_Report_{stamp}{source.suffix.lower() or '.txt'}"
    counter = 1
    while target.exists():
        target = ARCHIVE_DIR / f"SENTINEL_Report_{stamp}_{counter}{source.suffix.lower() or '.txt'}"
        counter += 1
    shutil.copy2(str(source), str(target))
    return target


def list_reports():
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    return sorted(
        [p for p in ARCHIVE_DIR.iterdir() if p.is_file() and p.suffix.lower() in (".txt", ".csv")],
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )
