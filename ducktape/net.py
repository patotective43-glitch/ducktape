import json
import shutil
import threading
import urllib.request
from pathlib import Path
from typing import Callable, Optional

from .config import USER_AGENT

ProgressFn = Callable[[int, Optional[int]], None]


class Cancelled(Exception):
    pass


def _open(url: str, timeout: float):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(req, timeout=timeout)


def fetch_json(url: str, timeout: float = 15):
    with _open(url, timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def download(url: str, dest: Path, on_progress: Optional[ProgressFn] = None,
             cancel: Optional[threading.Event] = None) -> Path:
    """Descarga a un .part y lo renombra al final, para no dejar archivos a medias."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    with _open(url, 60) as resp, open(part, "wb") as fh:
        total = resp.headers.get("Content-Length")
        total = int(total) if total and total.isdigit() else None
        done = 0
        while True:
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            chunk = resp.read(256 * 1024)
            if not chunk:
                break
            fh.write(chunk)
            done += len(chunk)
            if on_progress:
                on_progress(done, total)
    try:
        part.replace(dest)
    except OSError:
        # Algunos antivirus o carpetas redirigidas impiden renombrar: se copia.
        shutil.copyfile(part, dest)
        part.unlink(missing_ok=True)
    return dest
