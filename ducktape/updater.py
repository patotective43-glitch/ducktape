"""Actualización de la propia app a partir de las releases de GitHub."""
import logging
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from . import net
from .config import GITHUB_REPO, TEMP_DIR, VERSION

log = logging.getLogger(__name__)


@dataclass
class Release:
    version: str
    installer_url: str


def _as_tuple(version: str) -> tuple:
    return tuple(int(n) for n in re.findall(r"\d+", version)[:3])


def check() -> Optional[Release]:
    """Devuelve la release si es más nueva que esta versión, o None."""
    try:
        data = net.fetch_json(f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest")
    except Exception:
        log.info("No se ha podido consultar GitHub", exc_info=True)
        return None
    tag = str(data.get("tag_name", ""))
    if not tag or _as_tuple(tag) <= _as_tuple(VERSION):
        return None
    for asset in data.get("assets", []):
        name = asset.get("name", "")
        if name.lower().endswith("setup.exe"):
            return Release(tag.lstrip("vV"), asset["browser_download_url"])
    log.warning("La release %s no tiene instalador adjunto", tag)
    return None


def download(release: Release, on_progress=None) -> Path:
    dest = TEMP_DIR / f"DuckTape-{release.version}-Setup.exe"
    log.info("Descargando actualización %s", release.version)
    return net.download(release.installer_url, dest, on_progress)


def launch(setup: Path) -> None:
    """Lanza el instalador. La app debe cerrarse justo después para que pueda sustituirla."""
    log.info("Lanzando instalador %s", setup)
    # /SILENT muestra solo una barra de progreso, sin preguntas. Al acabar, el propio
    # instalador vuelve a abrir la app (entrada [Run] sin skipifsilent).
    subprocess.Popen([str(setup), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
                     close_fds=True)


def is_installed_build() -> bool:
    return getattr(sys, "frozen", False)
