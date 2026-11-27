import json
import logging
from pathlib import Path

from .config import SETTINGS_FILE

log = logging.getLogger(__name__)


def _default_folder() -> str:
    downloads = Path.home() / "Downloads"
    return str(downloads if downloads.exists() else Path.home())


DEFAULTS = {
    "out_dir": _default_folder(),
    "format": "mp3",
    "audio_quality": "192",
    "video_quality": "1080",
    "playlist": False,
    "tags": False,
    "appearance": "dark",
    "deno_checked": 0,
}


def load() -> dict:
    data = dict(DEFAULTS)
    try:
        stored = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        if isinstance(stored, dict):
            data.update({k: v for k, v in stored.items() if k in DEFAULTS})
    except FileNotFoundError:
        pass
    except (OSError, ValueError):
        log.exception("No se han podido leer los ajustes, uso los de fábrica")
    if not Path(data["out_dir"]).is_dir():
        data["out_dir"] = DEFAULTS["out_dir"]
    return data


def save(data: dict) -> None:
    try:
        SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        log.exception("No se han podido guardar los ajustes")
