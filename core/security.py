"""Defensive, read-only local system health and connection-change analysis."""
import os
import psutil
from datetime import datetime

def get_system_health():
    """Return CPU, memory and system-drive usage percentages."""
    cpu = psutil.cpu_percent(interval=None)
    memory = psutil.virtual_memory()
    try:
        disk = psutil.disk_usage(os.path.abspath(os.sep))
        disk_percent = float(disk.percent)
    except (OSError, PermissionError):
        disk_percent = 0.0
    return {
        "cpu": float(cpu),
        "memory": float(memory.percent),
        "disk": disk_percent,
        "timestamp": datetime.now()
    }

class ConnectionChangeTracker:
    """Compare local OS connection snapshots; this is not an intrusion detector."""
    def __init__(self):
        self.previous = None

    @staticmethod
    def _signature(records):
        return {
            (row.get("protocol"), row.get("local"), row.get("remote"),
             row.get("status"), row.get("pid"))
            for row in records
        }

    def compare(self, records):
        current = self._signature(records)
        if self.previous is None:
            self.previous = current
            return {"new": [], "ended": [], "first_sample": True}
        added = current - self.previous
        removed = self.previous - current
        self.previous = current
        return {
            "new": sorted(added, key=str),
            "ended": sorted(removed, key=str),
            "first_sample": False
        }

def classify_event(category, message):
    """Assign a simple display severity from known local event categories."""
    category = str(category).upper()
    message = str(message).lower()
    if category in ("ERROR", "FAILURE") or "failed" in message or "denied" in message:
        return "WARNING"
    if category in ("CONNECTION_CHANGE", "RESOURCE"):
        return "NOTICE"
    return "INFO"
