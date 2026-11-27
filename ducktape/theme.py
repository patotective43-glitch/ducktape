"""Colores y tipografía sacados del icono. Cada par (claro, oscuro) pasa WCAG AA.

Rojo del fondo del icono como único acento (botón principal, barras, casillas).
Neutros del gris carbón de los auriculares y el blanco del pato.
Tipografía redondeada como los trazos del dibujo: Fredoka para títulos,
Nunito para el texto. Van dentro de la app con otro nombre (licencia OFL).
"""
import ctypes
import logging
import sys
from pathlib import Path

import customtkinter as ctk

log = logging.getLogger(__name__)

BG = ("#F6F4F2", "#1B1A1F")
SURFACE = ("#FFFFFF", "#26252C")
SURFACE_ALT = ("#ECE8E4", "#34323B")  # botones secundarios
SURFACE_ALT_HOVER = ("#E0DBD5", "#403E48")
BORDER = ("#E2DED9", "#34323B")
TEXT = ("#1F1D24", "#F2F0F5")
TEXT_MUTED = ("#5D5A66", "#ABA8B5")
ACCENT = ("#E90310", "#E90310")
ACCENT_HOVER = ("#C8020D", "#FF2430")
ON_ACCENT = ("#FFFFFF", "#FFFFFF")
FOCUS = ("#D0020E", "#FF4D57")
ERROR = ("#D0020E", "#FF6B73")
TRACK = ("#ECE8E4", "#34323B")

DISPLAY = "DuckTape Display"
TEXT_FAMILY = "DuckTape Text"
FALLBACK = "Segoe UI"
_loaded = False


def assets_dir() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / "assets"


def load_fonts() -> None:
    """Registra las fuentes solo para este proceso, sin instalarlas en Windows."""
    global _loaded
    fr_private = 0x10
    ok = 0
    for ttf in (assets_dir() / "fonts").glob("*.ttf"):
        ok += ctypes.windll.gdi32.AddFontResourceExW(str(ttf), fr_private, 0) > 0
    _loaded = ok >= 3
    if not _loaded:
        log.warning("No se han podido cargar las fuentes propias, uso %s", FALLBACK)


def font(size=13, weight="normal"):
    return ctk.CTkFont(family=TEXT_FAMILY if _loaded else FALLBACK, size=size, weight=weight)


def display(size=24):
    if _loaded:
        return ctk.CTkFont(family=DISPLAY, size=size)
    return ctk.CTkFont(family=FALLBACK, size=size, weight="bold")


def apply(mode: str = "dark") -> None:
    load_fonts()
    ctk.set_appearance_mode(mode if mode in ("dark", "light") else "dark")
    ctk.set_default_color_theme("blue")
    t = ctk.ThemeManager.theme
    t["CTk"]["fg_color"] = list(BG)
    t["CTkToplevel"]["fg_color"] = list(BG)
    t["CTkFrame"].update(fg_color=list(SURFACE), top_fg_color=list(SURFACE),
                         border_color=list(BORDER), corner_radius=10)
    t["CTkButton"].update(fg_color=list(SURFACE_ALT), hover_color=list(SURFACE_ALT_HOVER),
                          text_color=list(TEXT), border_color=list(BORDER),
                          text_color_disabled=list(TEXT_MUTED), corner_radius=8)
    t["CTkLabel"]["text_color"] = list(TEXT)
    t["CTkCheckBox"].update(fg_color=list(ACCENT), hover_color=list(ACCENT_HOVER),
                            border_color=list(TEXT_MUTED), checkmark_color=list(ON_ACCENT),
                            text_color=list(TEXT), corner_radius=5)
    t["CTkProgressBar"].update(fg_color=list(TRACK), progress_color=list(ACCENT))
    t["CTkTextbox"].update(fg_color=list(SURFACE), border_color=list(BORDER),
                           text_color=list(TEXT), corner_radius=10)
    t["CTkScrollbar"].update(button_color=list(BORDER), button_hover_color=list(TEXT_MUTED))
    t["CTkScrollableFrame"]["label_fg_color"] = list(BG)
