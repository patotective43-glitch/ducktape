import itertools
import logging
import os
import re
import subprocess
import time
from dataclasses import dataclass, field
from typing import Callable

from . import tools
from .config import TEMP_DIR

log = logging.getLogger(__name__)

AUDIO_FORMATS = ("mp3", "m4a", "wav", "flac")
LOSSLESS = ("wav", "flac")

URL_RE = re.compile(
    r"https?://\S+"
    r"|(?:www\.|m\.|music\.)?(?:youtube\.com|youtu\.be)/\S+",
    re.IGNORECASE,
)

_ids = itertools.count(1)


def find_urls(text: str) -> list:
    seen, urls = set(), []
    for match in URL_RE.findall(text):
        url = match.rstrip(").,;'\"")
        if not url.lower().startswith("http"):
            url = "https://" + url
        if url not in seen:
            seen.add(url)
            urls.append(url)
    return urls


@dataclass
class Options:
    out_dir: str
    fmt: str = "mp3"
    audio_quality: str = "192"
    video_quality: str = "1080"
    playlist: bool = False
    tags: bool = False


@dataclass
class Job:
    url: str
    opts: Options
    id: int = field(default_factory=lambda: next(_ids))
    state: str = "queued"  # queued, running, done, error, cancelled
    title: str = ""
    files: list = field(default_factory=list)
    message: str = ""  # texto final para la persona (error o aviso)


def build_args(job: Job) -> list:
    o = job.opts
    if o.playlist:
        # Cada lista va a su propia subcarpeta; un vídeo suelto, a la carpeta elegida (".").
        template = "%(playlist_title|.)s/%(title)s.%(ext)s"
    else:
        template = "%(title)s.%(ext)s"

    args = [
        tools.YTDLP,
        "--ignore-config", "--no-colors", "--newline", "--progress",
        "--encoding", "utf-8",
        "--ffmpeg-location", tools.BIN_DIR,
        "--js-runtimes", f"deno:{tools.DENO}",
        "-P", o.out_dir, "-P", f"temp:{TEMP_DIR}",
        "-o", template,
        "--print", "before_dl:@@T %(playlist_index|)s|%(n_entries|)s|%(title)s",
        "--print", "after_move:@@F %(filepath)s",
        "--progress-template", "download:@@P %(progress._percent_str)s",
        "--progress-template", "postprocess:@@C",
        "--yes-playlist" if o.playlist else "--no-playlist",
    ]

    if o.fmt == "mp4":
        height = "" if o.video_quality == "max" else f":{o.video_quality}"
        args += ["-S", f"res{height},vcodec:h264,acodec:aac", "--merge-output-format", "mp4"]
    else:
        args += ["-f", "bestaudio/best", "-x", "--audio-format", o.fmt]
        if o.fmt not in LOSSLESS:
            args += ["--audio-quality", f"{o.audio_quality}K"]

    if o.tags:
        args += ["--embed-metadata"]
        if o.fmt != "wav":
            args += ["--embed-thumbnail", "--convert-thumbnails", "jpg"]
            if o.fmt != "mp4":
                # Portada cuadrada: recorta la miniatura 16:9 al centro.
                args += ["--ppa", "ThumbnailsConvertor+ffmpeg_o:-c:v mjpeg -qmin 1 -qscale:v 1 "
                                  "-vf crop=\"'if(gt(ih,iw),iw,ih)':'if(gt(iw,ih),ih,iw)'\""]

    args += ["--", job.url]
    return [str(a) for a in args]


ERRORS = [
    (("private video",), "Es un vídeo privado."),
    (("confirm your age", "age-restricted", "inappropriate for some users"),
     "Tiene restricción de edad y no se puede descargar sin iniciar sesión."),
    (("not a bot",), "YouTube ha bloqueado la descarga de momento. Prueba dentro de un rato."),
    (("video unavailable", "this video is unavailable", "has been removed", "does not exist"),
     "Este vídeo no está disponible."),
    (("unsupported url", "is not a valid url"), "Este enlace no es de un vídeo compatible."),
    (("getaddrinfo", "failed to resolve", "network is unreachable", "timed out",
      "connection reset", "no address associated"),
     "No hay conexión a internet o se ha cortado."),
    (("http error 404",), "En este enlace no hay nada que descargar. Revisa que esté bien copiado."),
    (("http error 403", "requested format is not available", "signature", "n challenge",
      "js runtime"),
     "YouTube ha cambiado algo. Pulsa «Reparar componentes» abajo y vuelve a intentarlo."),
    (("no space left",), "No queda espacio en el disco."),
    (("permission denied", "access is denied"), "No se puede escribir en la carpeta elegida."),
]


def friendly_error(raw: str) -> str:
    low = raw.lower()
    for needles, text in ERRORS:
        if any(n in low for n in needles):
            return text
    detail = raw.removeprefix("ERROR:").strip()
    detail = re.sub(r"^\[[^\]]+\]\s*[^:\s]+:\s*", "", detail)  # quita "[youtube] abc123:"
    detail = re.sub(r"\s*\(caused by .*$", "", detail)
    if len(detail) > 140:
        detail = detail[:140] + "…"
    return f"No se ha podido descargar. {detail}"


# Eventos que recibe la interfaz: (job_id, tipo, dato)
#   title    -> str        texto a mostrar como título
#   progress -> float      0..1
#   stage    -> str        texto de estado
#   file     -> str        ruta final de un archivo terminado
Emit = Callable[[int, str, object], None]


def run(job: Job, emit: Emit, cancel) -> None:
    args = build_args(job)
    log.info("Ejecutando: %s", subprocess.list2cmdline(args))
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "NO_COLOR": "1"}
    proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, env=env,
                            creationflags=tools.CREATE_NO_WINDOW)
    cancel.proc = proc
    started = time.time()
    last_error = ""
    errors = 0
    downloading = False
    try:
        for raw in iter(proc.stdout.readline, b""):
            line = raw.decode("utf-8", errors="replace").rstrip()
            if not line:
                continue
            if line.startswith("@@T "):
                idx, total, title = (line[4:].split("|", 2) + ["", ""])[:3]
                job.title = title
                prefix = f"{idx} de {total} · " if idx and total and total != "1" else ""
                emit(job.id, "title", prefix + title)
                emit(job.id, "stage", "Descargando")
                emit(job.id, "progress", 0.0)
                downloading = False
            elif line.startswith("@@P "):
                m = re.search(r"([\d.]+)%", line)
                if m:
                    downloading = True
                    emit(job.id, "progress", min(float(m.group(1)) / 100, 1.0))
            elif line.startswith("@@C"):
                # Antes de descargar también corren pasos internos; solo se avisa después.
                if downloading:
                    emit(job.id, "stage", "Convirtiendo")
            elif line.startswith("@@F "):
                path = line[4:].strip()
                job.files.append(path)
                emit(job.id, "file", path)
            elif line.startswith("ERROR:"):
                log.warning(line)
                last_error = line
                errors += 1
            else:
                log.debug(line)
        proc.wait()
    finally:
        cancel.proc = None
        _clean_temp()

    if cancel.is_set():
        job.state = "cancelled"
    elif proc.returncode == 0 or (job.files and not errors):
        job.state = "done"
        if job.files and all(_older_than(f, started) for f in job.files):
            job.message = "Ya estaba en la carpeta, no se ha vuelto a descargar"
    elif job.files:
        # Playlist con algún vídeo que ha fallado: el resto sí se ha bajado.
        job.state = "done"
        job.message = f"Hecho, pero {errors} no se han podido descargar"
    else:
        job.state = "error"
        job.message = friendly_error(last_error or f"código {proc.returncode}")


def _clean_temp() -> None:
    """Borra los restos de la última descarga. Solo hay una descarga a la vez."""
    for leftover in sorted(TEMP_DIR.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        try:
            if leftover.is_dir():
                leftover.rmdir()
            else:
                leftover.unlink()
        except OSError:
            log.info("No se ha podido borrar %s", leftover)


def _older_than(path: str, moment: float) -> bool:
    try:
        return os.path.getmtime(path) < moment - 1
    except OSError:
        return False


class Cancel:
    """Señal de cancelación que además sabe qué proceso hay que cortar."""

    def __init__(self):
        self._flag = False
        self.proc = None

    def is_set(self) -> bool:
        return self._flag

    def set(self) -> None:
        self._flag = True
        proc = self.proc
        if proc is not None and proc.poll() is None:
            # /T corta también los hijos (ffmpeg, deno).
            tools.run_hidden(["taskkill", "/T", "/F", "/PID", proc.pid])

    def clear(self) -> None:
        self._flag = False
