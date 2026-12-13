"""Per-user UI preferences, independent of temporary command line overrides."""
import json
import math
import os
from pathlib import Path
import tempfile


def settings_path():
    root = os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
    return Path(root) / "RazerMouseBattery" / "settings.json"


def load():
    try:
        data = json.loads(settings_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    clean = {}
    if data.get("language") in ("ru", "en"):
        clean["language"] = data["language"]
    if isinstance(data.get("alerts"), bool):
        clean["alerts"] = data["alerts"]
    seconds = data.get("interval")
    if type(seconds) in (float, int) and 5 <= seconds <= 86400 and math.isfinite(seconds):
        clean["interval"] = seconds
    return clean


def save(key, value):
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = load()
    data[key] = value
    temp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    pending = Path(temp.name)
    try:
        with temp:
            json.dump(data, temp, indent=2)
        os.replace(pending, path)
    finally:
        pending.unlink(missing_ok=True)
