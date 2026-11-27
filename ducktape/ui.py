import logging
import os
import queue
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image

from . import downloader, settings, theme, tools, updater
from .config import APP_NAME, VERSION
from .downloader import Job, Options
from .widgets import Choice, button, checkbox

log = logging.getLogger(__name__)

FORMATS = [
    ("mp3", "MP3 (audio)"),
    ("m4a", "M4A (audio)"),
    ("wav", "WAV (sin pérdida)"),
    ("flac", "FLAC (sin pérdida)"),
    ("mp4", "MP4 (vídeo)"),
]
AUDIO_QUALITY = [("128", "128 kbps"), ("192", "192 kbps"), ("320", "320 kbps")]
VIDEO_QUALITY = [("max", "La mejor"), ("1080", "1080p"), ("720", "720p"), ("480", "480p")]
LOSSLESS_QUALITY = [("lossless", "Sin pérdida")]

PAD = 20
MAX_WIDTH = 860  # ancho máximo de la columna de contenido


def asset(name: str) -> Path:
    return theme.assets_dir() / name


def shorten(path: str, limit: int = 44) -> str:
    if len(path) <= limit:
        return path
    keep = (limit - 1) // 2
    return path[:keep] + "…" + path[-keep:]


class JobRow(ctk.CTkFrame):
    def __init__(self, master, app, job: Job):
        super().__init__(master, border_width=1)
        self.app = app
        self.job = job
        self.grid_columnconfigure(0, weight=1)

        self.title = ctk.CTkLabel(self, text=job.url, font=theme.font(13, "bold"),
                                  anchor="w", justify="left")
        self.title.grid(row=0, column=0, sticky="ew", padx=(12, 8), pady=(10, 0))
        self.status = ctk.CTkLabel(self, text="En cola", font=theme.font(12),
                                   text_color=theme.TEXT_MUTED, anchor="w", justify="left")
        self.status.grid(row=1, column=0, sticky="ew", padx=(12, 8))
        self.bar = ctk.CTkProgressBar(self, height=4, corner_radius=2)
        self.bar.set(0)
        self.bar.grid(row=2, column=0, columnspan=2, sticky="ew", padx=12, pady=(4, 12))
        self.action = button(self, "Quitar", self.on_action, width=96)
        self.action.grid(row=0, column=1, rowspan=2, padx=(0, 12), pady=(10, 0), sticky="e")
        self.bind("<Configure>", self._wrap)

    def _wrap(self, event):
        width = max(event.width - 140, 120)
        self.title.configure(wraplength=width)
        self.status.configure(wraplength=width)

    def set_title(self, text):
        self.title.configure(text=text)

    def set_stage(self, text, error=False):
        self.status.configure(text=text, text_color=theme.ERROR if error else theme.TEXT_MUTED)

    def set_progress(self, value):
        self.bar.set(value)
        self.set_stage(f"Descargando {value * 100:.0f} %")

    def refresh(self):
        job = self.job
        # La barra solo aparece cuando hay progreso que enseñar; vacía se ve como un punto suelto.
        if job.state in ("running", "done"):
            self.bar.grid()
        else:
            self.bar.grid_remove()
        if job.state == "queued":
            self.set_stage("En cola")
            self.bar.set(0)
            self.action.configure(text="Quitar")
        elif job.state == "running":
            self.set_stage("Empezando…")
            self.action.configure(text="Detener")
        elif job.state == "done":
            self.bar.set(1)
            self.set_stage(job.message or "Hecho")
            self.action.configure(text="Mostrar")
        elif job.state == "error":
            self.bar.set(0)
            self.set_stage(job.message, error=True)
            self.action.configure(text="Reintentar")
        elif job.state == "cancelled":
            self.bar.set(0)
            self.set_stage("Detenido")
            self.action.configure(text="Reintentar")

    def on_action(self):
        state = self.job.state
        if state == "queued":
            self.app.remove_job(self.job)
        elif state == "running":
            self.app.cancel_current()
        elif state == "done":
            self.app.reveal(self.job)
        else:
            self.app.retry(self.job)


class App(ctk.CTk):
    def __init__(self):
        self.cfg = settings.load()
        theme.apply(self.cfg["appearance"])
        super().__init__()
        self.events = queue.Queue()
        self.jobs: list[Job] = []
        self.rows: dict[int, JobRow] = {}
        self.wake = threading.Event()
        self.tools_ready = threading.Event()
        self.cancel = downloader.Cancel()
        self.current: Job | None = None
        self.ytdlp_version = ""

        self.title(APP_NAME)
        # En portátiles pequeños 820 de alto no cabe con el zoom de Windows.
        scale = ctk.ScalingTracker.get_window_scaling(self)
        fits = int(self.winfo_screenheight() / scale * 0.88)
        self.geometry(f"760x{max(700, min(820, fits))}")
        self.minsize(560, 700)
        icon = asset("icon.ico")
        if icon.exists():
            # default= lo aplica también a los diálogos; la barra de tareas usa este icono
            # porque run.py da a la app su propio AppUserModelID.
            self.iconbitmap(default=str(icon))
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self._build()
        self._refresh_quality()
        self._update_empty_state()

        threading.Thread(target=self._worker, daemon=True).start()
        threading.Thread(target=self._startup, daemon=True).start()
        self.after(80, self._pump)
        self.links.focus_set()

    # ---------- interfaz ----------

    def _build(self):
        # Todo va en una columna centrada: con la ventana maximizada en una pantalla
        # ancha, las filas estiradas de lado a lado se leen mal.
        body = self.body = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(5, weight=1)
        body.place(relx=0.5, y=0, anchor="n", relwidth=1.0, relheight=1.0)
        self.bind("<Configure>", self._place_body, add="+")

        header = ctk.CTkFrame(body, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=PAD, pady=(PAD, 2))
        logo = asset("icon-256.png")
        if logo.exists():
            img = Image.open(logo)
            ctk.CTkLabel(header, text="", image=ctk.CTkImage(img, img, size=(52, 52))).grid(
                row=0, column=0, rowspan=2, padx=(0, 12))
        ctk.CTkLabel(header, text=APP_NAME, font=theme.display(28), anchor="w",
                     height=30).grid(row=0, column=1, sticky="sw")
        ctk.CTkLabel(header, text="De YouTube a tu carpeta, en audio o en vídeo.",
                     font=theme.font(13), text_color=theme.TEXT_MUTED, anchor="w",
                     height=20).grid(row=1, column=1, sticky="nw")

        # Aviso de estado: primera instalación, errores de componentes y actualización.
        self.banner = ctk.CTkFrame(body, border_width=1)
        self.banner.grid_columnconfigure(0, weight=1)
        self.banner_text = ctk.CTkLabel(self.banner, text="", font=theme.font(13),
                                        anchor="w", justify="left", wraplength=440)
        self.banner_text.grid(row=0, column=0, sticky="ew", padx=12, pady=10)
        self.banner_button = button(self.banner, "", lambda: None, width=110)
        self.banner_bar = ctk.CTkProgressBar(self.banner, height=4, corner_radius=2)

        # Enlaces
        links_box = ctk.CTkFrame(body, fg_color="transparent")
        links_box.grid(row=2, column=0, sticky="ew", padx=PAD, pady=(12, 0))
        links_box.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(links_box, text="Enlaces", font=theme.display(18), anchor="w").grid(
            row=0, column=0, sticky="w")
        self.links = ctk.CTkTextbox(links_box, height=80, border_width=1, font=theme.font(13),
                                    wrap="none")
        button(links_box, "Pegar", self.paste, width=90).grid(row=0, column=1, rowspan=2,
                                                              sticky="e", pady=(0, 6))
        ctk.CTkLabel(links_box, text="Uno por línea. Valen vídeos y listas de reproducción.",
                     font=theme.font(12), text_color=theme.TEXT_MUTED, anchor="w").grid(
            row=1, column=0, sticky="w", pady=(0, 6))
        self.links.grid(row=2, column=0, columnspan=2, sticky="ew")
        self.links.bind("<KeyRelease>", lambda _e: self._count_links())
        self.links.bind("<Control-Return>", lambda _e: (self.start(), "break")[1])
        self.links.bind("<Tab>", lambda _e: (self.links.tk_focusNext().focus_set(), "break")[1])
        self.link_count = ctk.CTkLabel(links_box, text="", font=theme.font(12),
                                       text_color=theme.TEXT_MUTED, anchor="e", height=18)
        self.link_count.grid(row=3, column=0, columnspan=2, sticky="e")

        # Opciones
        opts = ctk.CTkFrame(body, border_width=1)
        opts.grid(row=3, column=0, sticky="ew", padx=PAD, pady=(2, 0))
        opts.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(opts, text="Guardar en", font=theme.font(13), anchor="w").grid(
            row=0, column=0, sticky="w", padx=(14, 10), pady=(14, 6))
        self.folder_label = ctk.CTkLabel(opts, text=shorten(self.cfg["out_dir"]),
                                         font=theme.font(13), text_color=theme.TEXT_MUTED,
                                         anchor="w")
        self.folder_label.grid(row=0, column=1, sticky="ew", pady=(14, 6))
        button(opts, "Cambiar carpeta", self.pick_folder, width=130).grid(
            row=0, column=2, padx=14, pady=(14, 6))

        ctk.CTkLabel(opts, text="Formato", font=theme.font(13), anchor="w").grid(
            row=1, column=0, sticky="w", padx=(14, 10), pady=6)
        pick = ctk.CTkFrame(opts, fg_color="transparent")
        pick.grid(row=1, column=1, columnspan=2, sticky="w", pady=6)
        self.format_choice = Choice(pick, FORMATS, self.cfg["format"], self._format_changed,
                                    width=170)
        self.format_choice.grid(row=0, column=0)
        ctk.CTkLabel(pick, text="Calidad", font=theme.font(13)).grid(row=0, column=1,
                                                                     padx=(16, 10))
        self.quality_choice = Choice(pick, AUDIO_QUALITY, self.cfg["audio_quality"],
                                     self._quality_changed, width=120)
        self.quality_choice.grid(row=0, column=2)

        self.playlist_var = tk.BooleanVar(value=self.cfg["playlist"])
        self.tags_var = tk.BooleanVar(value=self.cfg["tags"])
        checkbox(opts, "Si el enlace es de una lista, bajar la lista entera",
                 self.playlist_var, self._save_checks).grid(
            row=2, column=0, columnspan=3, sticky="w", padx=14, pady=(10, 4))
        checkbox(opts, "Añadir portada, título y artista al archivo",
                 self.tags_var, self._save_checks).grid(
            row=3, column=0, columnspan=3, sticky="w", padx=14, pady=(4, 14))

        self.go = button(body, "Descargar", self.start, primary=True)
        self.go.grid(row=4, column=0, sticky="ew", padx=PAD, pady=(16, 8))
        self.hint = ctk.CTkLabel(body, text="", font=theme.font(12), text_color=theme.ERROR,
                                 anchor="w")

        # Cola
        queue_box = ctk.CTkFrame(body, fg_color="transparent")
        queue_box.grid(row=5, column=0, sticky="nsew", padx=PAD, pady=(8, 0))
        queue_box.grid_columnconfigure(0, weight=1)
        queue_box.grid_rowconfigure(1, weight=1)
        head = ctk.CTkFrame(queue_box, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        head.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(head, text="Descargas", font=theme.display(18)).grid(
            row=0, column=0, sticky="w")
        self.summary = ctk.CTkLabel(head, text="", font=theme.font(12),
                                    text_color=theme.TEXT_MUTED)
        self.summary.grid(row=0, column=1, sticky="w", padx=10)
        button(head, "Abrir carpeta", self.open_folder, width=110).grid(row=0, column=2)
        self.clear_btn = button(head, "Quitar terminadas", self.clear_finished, width=130)
        self.clear_btn.grid(row=0, column=3, padx=(8, 0))

        self.list = ctk.CTkScrollableFrame(queue_box, fg_color="transparent", corner_radius=0,
                                           height=110)
        self.list.grid(row=1, column=0, sticky="nsew")
        self.list.grid_columnconfigure(0, weight=1)
        self.empty = ctk.CTkLabel(
            self.list, font=theme.font(13), text_color=theme.TEXT_MUTED, justify="left",
            text="Todavía no hay descargas.\nPega uno o varios enlaces arriba y pulsa Descargar.")

        # Pie
        foot = ctk.CTkFrame(body, fg_color="transparent")
        foot.grid(row=6, column=0, sticky="ew", padx=PAD, pady=(8, 14))
        foot.grid_columnconfigure(0, weight=1)
        self.foot_text = ctk.CTkLabel(foot, text=f"Versión {VERSION}", font=theme.font(12),
                                      text_color=theme.TEXT_MUTED, anchor="w")
        self.foot_text.grid(row=0, column=0, sticky="w")
        self.mode_btn = button(foot, "", self.toggle_mode, width=110)
        self.mode_btn.grid(row=0, column=1, padx=(0, 8))
        self._label_mode_button()
        self.repair_btn = button(foot, "Reparar componentes", self.repair, width=150)
        self.repair_btn.grid(row=0, column=2)

    def _place_body(self, event):
        if event.widget is not self:
            return
        scale = ctk.ScalingTracker.get_window_scaling(self)
        share = min(1.0, MAX_WIDTH * scale / max(event.width, 1))
        self.body.place(relx=0.5, y=0, anchor="n", relwidth=share, relheight=1.0)

    def toggle_mode(self):
        self.cfg["appearance"] = "light" if self.cfg["appearance"] == "dark" else "dark"
        ctk.set_appearance_mode(self.cfg["appearance"])
        settings.save(self.cfg)
        self._label_mode_button()

    def _label_mode_button(self):
        self.mode_btn.configure(text="Modo claro" if self.cfg["appearance"] == "dark"
                                else "Modo oscuro")

    def show_banner(self, text, action=None, action_text="", progress=None, error=False):
        self.banner.grid(row=1, column=0, sticky="ew", padx=PAD, pady=(4, 0))
        self.banner_text.configure(text=text, text_color=theme.ERROR if error else theme.TEXT)
        if action:
            self.banner_button.configure(text=action_text, command=action)
            self.banner_button.grid(row=0, column=1, padx=(0, 12), pady=10)
        else:
            self.banner_button.grid_remove()
        if progress is None:
            self.banner_bar.grid_remove()
        else:
            self.banner_bar.grid(row=1, column=0, columnspan=2, sticky="ew", padx=12,
                                 pady=(0, 12))
            if progress == "busy":
                self.banner_bar.configure(mode="indeterminate")
                self.banner_bar.start()
            else:
                self.banner_bar.stop()
                self.banner_bar.configure(mode="determinate")
                self.banner_bar.set(progress)

    def hide_banner(self):
        self.banner_bar.stop()
        self.banner.grid_remove()

    def _set_hint(self, text):
        if text:
            self.hint.configure(text=text)
            self.hint.grid(row=4, column=0, sticky="sw", padx=PAD, pady=(0, 0))
            self.go.grid_configure(pady=(16, 26))
        else:
            self.hint.grid_remove()
            self.go.grid_configure(pady=(16, 8))

    def _count_links(self):
        n = len(downloader.find_urls(self.links.get("1.0", "end")))
        self.link_count.configure(text="" if n == 0 else f"{n} enlace" + ("s" if n > 1 else ""))
        if n:
            self._set_hint("")

    def _update_empty_state(self):
        if self.rows:
            self.empty.grid_remove()
        else:
            self.empty.grid(row=0, column=0, sticky="w", pady=12)
        counts = {}
        for j in self.jobs:
            counts[j.state] = counts.get(j.state, 0) + 1
        parts = []
        if counts.get("done"):
            n = counts["done"]
            parts.append(f"{n} terminada" + ("s" if n > 1 else ""))
        if counts.get("running"):
            parts.append("1 en curso")
        if counts.get("queued"):
            parts.append(f"{counts['queued']} en cola")
        if counts.get("error"):
            parts.append(f"{counts['error']} con error")
        self.summary.configure(text=" · ".join(parts))

    # ---------- opciones ----------

    def _format_changed(self, fmt):
        self.cfg["format"] = fmt
        settings.save(self.cfg)
        self._refresh_quality()

    def _refresh_quality(self):
        fmt = self.cfg["format"]
        if fmt == "mp4":
            self.quality_choice.set_options(VIDEO_QUALITY, self.cfg["video_quality"])
            self.quality_choice.configure(state="normal")
        elif fmt in downloader.LOSSLESS:
            self.quality_choice.set_options(LOSSLESS_QUALITY, "lossless")
            self.quality_choice.configure(state="disabled")
        else:
            self.quality_choice.set_options(AUDIO_QUALITY, self.cfg["audio_quality"])
            self.quality_choice.configure(state="normal")

    def _quality_changed(self, value):
        key = "video_quality" if self.cfg["format"] == "mp4" else "audio_quality"
        self.cfg[key] = value
        settings.save(self.cfg)

    def _save_checks(self):
        self.cfg["playlist"] = bool(self.playlist_var.get())
        self.cfg["tags"] = bool(self.tags_var.get())
        settings.save(self.cfg)

    def pick_folder(self):
        folder = filedialog.askdirectory(initialdir=self.cfg["out_dir"],
                                         title="Elige dónde guardar las descargas")
        if folder:
            self.cfg["out_dir"] = os.path.normpath(folder)
            self.folder_label.configure(text=shorten(self.cfg["out_dir"]))
            settings.save(self.cfg)

    def paste(self):
        try:
            text = self.clipboard_get()
        except tk.TclError:
            text = ""
        if not text.strip():
            self._set_hint("El portapapeles está vacío. Copia un enlace de YouTube primero.")
            return
        current = self.links.get("1.0", "end").strip()
        self.links.insert("end", ("\n" if current else "") + text.strip() + "\n")
        self._count_links()
        self.links.focus_set()

    # ---------- cola ----------

    def _download_options(self) -> Options:
        return Options(out_dir=self.cfg["out_dir"], fmt=self.cfg["format"],
                       audio_quality=self.cfg["audio_quality"],
                       video_quality=self.cfg["video_quality"],
                       playlist=self.cfg["playlist"], tags=self.cfg["tags"])

    def start(self):
        urls = downloader.find_urls(self.links.get("1.0", "end"))
        if not urls:
            self._set_hint("Pega al menos un enlace de YouTube en el cuadro de arriba.")
            self.links.focus_set()
            return
        if not os.path.isdir(self.cfg["out_dir"]):
            self._set_hint("La carpeta de destino ya no existe. Elige otra con «Cambiar carpeta».")
            return
        active = {j.url for j in self.jobs if j.state in ("queued", "running")}
        opts = self._download_options()
        for url in urls:
            if url in active:
                continue
            self._add_row(Job(url=url, opts=opts))
        self.links.delete("1.0", "end")
        self._count_links()
        self._set_hint("")
        self._update_empty_state()
        self.wake.set()

    def _add_row(self, job: Job):
        self.jobs.append(job)
        row = JobRow(self.list, self, job)
        row.grid(row=len(self.rows) + 1, column=0, sticky="ew", pady=(0, 8))
        self.rows[job.id] = row
        self._update_empty_state()

    def remove_job(self, job: Job):
        if job.state == "running":
            return
        self.jobs.remove(job)
        self.rows.pop(job.id).destroy()
        self._update_empty_state()

    def retry(self, job: Job):
        job.state = "queued"
        job.files.clear()
        job.message = ""
        job.opts = self._download_options()
        self.rows[job.id].refresh()
        self._update_empty_state()
        self.wake.set()

    def cancel_current(self):
        threading.Thread(target=self.cancel.set, daemon=True).start()

    def clear_finished(self):
        for job in [j for j in self.jobs if j.state in ("done", "error", "cancelled")]:
            self.remove_job(job)

    def reveal(self, job: Job):
        existing = [f for f in job.files if os.path.exists(f)]
        if len(existing) == 1:
            subprocess.Popen(f'explorer /select,"{existing[0]}"')
        elif existing:
            os.startfile(os.path.dirname(existing[0]))
        else:
            os.startfile(job.opts.out_dir)

    def open_folder(self):
        os.startfile(self.cfg["out_dir"])

    def _next_job(self):
        for job in self.jobs:
            if job.state == "queued":
                return job
        return None

    def _worker(self):
        while True:
            self.wake.wait()
            self.tools_ready.wait()
            job = self.current = self._call_ui(self._next_job)
            if job is None:
                self.wake.clear()
                continue
            job.state = "running"
            self.cancel.clear()
            self.events.put((job.id, "state", None))
            try:
                downloader.run(job, lambda *e: self.events.put(e), self.cancel)
            except Exception:
                log.exception("Fallo inesperado descargando %s", job.url)
                job.state = "error"
                job.message = "Ha fallado algo inesperado. Vuelve a intentarlo."
            self.current = None
            self.events.put((job.id, "state", None))

    def _call_ui(self, fn):
        """Ejecuta fn en el hilo de la interfaz y espera el resultado."""
        box = {}
        done = threading.Event()

        def run():
            box["v"] = fn()
            done.set()

        self.events.put((None, "call", run))
        done.wait()
        return box["v"]

    def _pump(self):
        try:
            while True:
                job_id, kind, data = self.events.get_nowait()
                if kind == "call":
                    data()
                    continue
                if kind == "ui":
                    data()
                    continue
                row = self.rows.get(job_id)
                if row is None:
                    continue
                if kind == "state":
                    row.refresh()
                    self._update_empty_state()
                elif kind == "title":
                    row.set_title(data)
                elif kind == "progress":
                    row.set_progress(data)
                elif kind == "stage":
                    row.set_stage(data)
        except queue.Empty:
            pass
        self.after(80, self._pump)

    def _ui(self, fn):
        self.events.put((None, "ui", fn))

    # ---------- componentes y actualizaciones ----------

    def _startup(self):
        self._ui(lambda: self._set_busy(True))
        need = tools.missing()
        if need:
            if not self._install(need, first=True):
                return
        else:
            self._ui(lambda: self.foot_text.configure(
                text=f"Versión {VERSION} · comprobando si yt-dlp está al día…"))
            self.ytdlp_version = tools.update_ytdlp()
        self.tools_ready.set()
        self._ui(lambda: self._set_busy(False))
        self._ui(self._show_versions)

        self.cfg["deno_checked"] = tools.update_deno_if_due(self.cfg.get("deno_checked", 0))
        settings.save(self.cfg)

        if updater.is_installed_build():
            release = updater.check()
            if release:
                self._auto_update(release)

    def _auto_update(self, release):
        """Descarga la versión nueva sin preguntar y la instala en cuanto no haya descargas."""
        def progress(done, total):
            frac = done / total if total else "busy"
            self._ui(lambda: self.show_banner(
                f"Descargando la versión {release.version} de {APP_NAME}. Se instalará sola.",
                progress=frac))

        try:
            setup = updater.download(release, progress)
        except Exception:
            # Sin conexión o GitHub caído: se vuelve a intentar la próxima vez que se abra.
            log.exception("No se ha podido descargar la actualización")
            self._ui(self.hide_banner)
            return
        self._ui(lambda: self._install_when_idle(release, setup))

    def _busy(self) -> bool:
        return self.current is not None or any(j.state == "queued" for j in self.jobs)

    def _install_when_idle(self, release, setup):
        if self._busy():
            self.show_banner(f"La versión {release.version} se instalará en cuanto terminen "
                             "las descargas.")
            self.after(2000, lambda: self._install_when_idle(release, setup))
            return
        self.go.configure(state="disabled", text="Actualizando…")
        self.show_banner(f"Instalando la versión {release.version}. "
                         f"{APP_NAME} se volverá a abrir sola en unos segundos.", progress="busy")
        try:
            updater.launch(setup)
        except OSError:
            log.exception("No se ha podido lanzar el instalador")
            self.hide_banner()
            self.go.configure(state="normal", text="Descargar")
            return
        self.after(800, self.destroy)

    def _install(self, components, first=False) -> bool:
        intro = ("Preparando la app. Solo pasa la primera vez y tarda un par de minutos."
                 if first else "Reinstalando componentes.")

        def status(text, frac):
            self._ui(lambda: self.show_banner(f"{intro}\n{text}",
                                              progress="busy" if frac is None else frac))

        try:
            tools.install(components, status)
        except Exception:
            log.exception("Fallo instalando componentes")
            self._ui(lambda: self.show_banner(
                "No se han podido descargar los componentes. Comprueba que hay conexión "
                "a internet y vuelve a intentarlo.", self._retry_install, "Reintentar",
                error=True))
            return False
        self.ytdlp_version = tools.ytdlp_version()
        self._ui(self.hide_banner)
        return True

    def _retry_install(self):
        self.hide_banner()
        threading.Thread(target=self._startup, daemon=True).start()

    def _set_busy(self, busy):
        self.go.configure(state="disabled" if busy else "normal",
                          text="Preparando…" if busy else "Descargar")
        self.repair_btn.configure(state="disabled" if busy else "normal")

    def _show_versions(self):
        text = f"Versión {VERSION}"
        if self.ytdlp_version:
            text += f" · yt-dlp {self.ytdlp_version}"
        self.foot_text.configure(text=text)

    def repair(self):
        if self.current is not None or any(j.state == "queued" for j in self.jobs):
            messagebox.showinfo(APP_NAME, "Espera a que terminen las descargas para reparar.")
            return
        if not messagebox.askyesno(
                APP_NAME, "Se volverán a descargar yt-dlp, ffmpeg y deno (unos 200 MB). "
                          "Sirve si las descargas fallan siempre. ¿Seguir?"):
            return
        self.tools_ready.clear()
        self._set_busy(True)

        def work():
            tools.remove_all()
            if self._install(list(tools.COMPONENTS)):
                self.tools_ready.set()
                self._ui(lambda: self._set_busy(False))
                self._ui(self._show_versions)

        threading.Thread(target=work, daemon=True).start()

    def on_close(self):
        if self._busy() and not messagebox.askyesno(
                APP_NAME, "Hay descargas en marcha. Si cierras, se detienen. ¿Cerrar igualmente?"):
            return
        if self.current is not None:
            self.cancel.set()
        self.destroy()
