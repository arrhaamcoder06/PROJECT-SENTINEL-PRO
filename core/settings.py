"""Small JSON-backed settings store for SENTINEL."""
import json
from pathlib import Path

SETTINGS_PATH = Path(__file__).resolve().parent.parent / "sentinel_settings.json"
DEFAULTS = {"alert_threshold": 90}

def load_settings():
    settings = dict(DEFAULTS)
    try:
        if SETTINGS_PATH.exists():
            data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                settings.update(data)
    except (OSError, ValueError, TypeError):
        pass
    try:
        settings["alert_threshold"] = max(50, min(99, int(settings["alert_threshold"])))
    except (ValueError, TypeError):
        settings["alert_threshold"] = DEFAULTS["alert_threshold"]
    return settings

def save_settings(settings):
    clean = dict(DEFAULTS)
    try:
        clean["alert_threshold"] = max(50, min(99, int(settings.get("alert_threshold", 90))))
    except (ValueError, TypeError):
        clean["alert_threshold"] = DEFAULTS["alert_threshold"]
    SETTINGS_PATH.write_text(json.dumps(clean, indent=2), encoding="utf-8")
    return clean
