"""Componentes externos que la app descarga y mantiene al día.

No van dentro del instalador: así yt-dlp se puede actualizar solo cada vez que
YouTube cambia algo, sin tener que publicar una versión nueva de la app.
"""
import logging
import os
import shutil
import subprocess
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from . import net
from .config import BIN_DIR, TEMP_DIR

log = logging.getLogger(__name__)

YTDLP = BIN_DIR / "yt-dlp.exe"
FFMPEG = BIN_DIR / "ffmpeg.exe"
FFPROBE = BIN_DIR / "ffprobe.exe"
DENO = BIN_DIR / "deno.exe"

CREATE_NO_WINDOW = 0x08000000
DENO_CHECK_EVERY = 14 * 24 * 3600


@dataclass
class Component:
    label: str
    url: str
    targets: tuple  # archivos que deja en BIN_DIR
    zipped: bool


COMPONENTS = [
    Component("yt-dlp", "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe",
              (YTDLP,), False),
    Component("ffmpeg", "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/"
                        "ffmpeg-master-latest-win64-gpl.zip", (FFMPEG, FFPROBE), True),
    Component("deno", "https://github.com/denoland/deno/releases/latest/download/"
                      "deno-x86_64-pc-windows-msvc.zip", (DENO,), True),
]

StatusFn = Callable[[str, Optional[float]], None]


def run_hidden(args, **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run([str(a) for a in args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace",
                          creationflags=CREATE_NO_WINDOW, **kwargs)


def missing() -> list:
    return [c for c in COMPONENTS if not all(t.exists() for t in c.targets)]


def _extract(zip_path: Path, targets: tuple) -> None:
    wanted = {t.name.lower(): t for t in targets}
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.namelist():
            name = member.rsplit("/", 1)[-1].lower()
            if name in wanted:
                with zf.open(member) as src, open(wanted[name], "wb") as dst:
                    shutil.copyfileobj(src, dst)
                del wanted[name]
    if wanted:
        raise RuntimeError(f"El zip no contiene: {', '.join(wanted)}")


def install(components: list, on_status: StatusFn, cancel=None) -> None:
    BIN_DIR.mkdir(parents=True, exist_ok=True)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    for comp in components:
        log.info("Descargando %s desde %s", comp.label, comp.url)

        def progress(done, total, label=comp.label):
            mb = done / 1_048_576
            if total:
                on_status(f"Descargando {label}: {mb:.0f} de {total / 1_048_576:.0f} MB", done / total)
            else:
                on_status(f"Descargando {label}: {mb:.0f} MB", None)

        on_status(f"Descargando {comp.label}", 0.0)
        if comp.zipped:
            zip_path = net.download(comp.url, TEMP_DIR / f"{comp.label}.zip", progress, cancel)
            on_status(f"Descomprimiendo {comp.label}", None)
            try:
                _extract(zip_path, comp.targets)
            finally:
                zip_path.unlink(missing_ok=True)
        else:
            net.download(comp.url, comp.targets[0], progress, cancel)


def remove_all() -> None:
    for comp in COMPONENTS:
        for target in comp.targets:
            target.unlink(missing_ok=True)


def ytdlp_version() -> str:
    try:
        return run_hidden([YTDLP, "--version"], timeout=60).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def update_ytdlp() -> str:
    """Actualiza yt-dlp a la última versión estable. Devuelve la versión final."""
    try:
        res = run_hidden([YTDLP, "-U"], timeout=180)
        log.info("yt-dlp -U: %s %s", res.stdout.strip(), res.stderr.strip())
    except (OSError, subprocess.SubprocessError):
        log.exception("Fallo al actualizar yt-dlp")
    return ytdlp_version()


def update_deno_if_due(last_check: float) -> float:
    """Actualiza deno como mucho cada dos semanas. Devuelve la nueva marca de tiempo."""
    now = time.time()
    if now - last_check < DENO_CHECK_EVERY:
        return last_check
    try:
        res = run_hidden([DENO, "upgrade"], timeout=600,
                         env={**os.environ, "NO_COLOR": "1"})
        log.info("deno upgrade: %s %s", res.stdout.strip(), res.stderr.strip())
    except (OSError, subprocess.SubprocessError):
        log.exception("Fallo al actualizar deno")
        return last_check
    return now
