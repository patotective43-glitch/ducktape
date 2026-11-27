"""Ayudas para que los controles de customtkinter se puedan usar con teclado.

customtkinter dibuja los botones en un canvas que por defecto no recibe el
foco con Tab ni muestra dónde está. Aquí se activa ambas cosas.
"""
import tkinter as tk

import customtkinter as ctk

from . import theme


def keyboard(widget, activate=None, ring=theme.FOCUS):
    canvas = widget._canvas
    canvas.configure(takefocus=1)
    rest_width = widget.cget("border_width")
    rest_color = widget.cget("border_color")

    def focus_in(_):
        widget.configure(border_width=2, border_color=ring)

    def focus_out(_):
        widget.configure(border_width=rest_width, border_color=rest_color)

    canvas.bind("<FocusIn>", focus_in, add="+")
    canvas.bind("<FocusOut>", focus_out, add="+")
    if activate is None:
        activate = widget.invoke if hasattr(widget, "invoke") else widget.toggle
    for key in ("<Return>", "<space>"):
        canvas.bind(key, lambda _e: (activate(), "break")[1])
    return widget


def button(master, text, command, primary=False, **kw):
    opts = dict(text=text, command=command, font=theme.font(13), height=32)
    if primary:
        opts.update(fg_color=theme.ACCENT, hover_color=theme.ACCENT_HOVER,
                    text_color=theme.ON_ACCENT, text_color_disabled=theme.ON_ACCENT,
                    font=theme.display(17), height=48, corner_radius=10)
    opts.update(kw)
    b = ctk.CTkButton(master, **opts)
    return keyboard(b, ring=theme.TEXT if primary else theme.FOCUS)


def checkbox(master, text, variable, command=None):
    c = ctk.CTkCheckBox(master, text=text, variable=variable, command=command,
                        font=theme.font(13), checkbox_width=20, checkbox_height=20,
                        border_width=2)
    return keyboard(c)


class Choice(ctk.CTkButton):
    """Botón que abre un menú nativo de opciones. Se maneja con flechas y Enter."""

    def __init__(self, master, options, value, command, **kw):
        super().__init__(master, text="", command=self._open, anchor="w",
                         font=theme.font(13), height=32, **kw)
        self._choices = list(options)
        self._on_pick = command
        self._var = tk.StringVar(value=value)
        self._menu = None
        keyboard(self)
        self._render()

    def set_options(self, options, value):
        self._choices = list(options)
        self._var.set(value)
        self._render()

    def get(self):
        return self._var.get()

    def _render(self):
        label = dict(self._choices).get(self._var.get(), "")
        self.configure(text=f"{label}  ▾")

    def _open(self):
        mode = 1 if ctk.get_appearance_mode() == "Dark" else 0
        self._menu = tk.Menu(self, tearoff=0, font=theme.font(12),
                             bg=theme.SURFACE[mode], fg=theme.TEXT[mode],
                             activebackground=theme.ACCENT[mode],
                             activeforeground=theme.ON_ACCENT[mode])
        for key, label in self._choices:
            self._menu.add_radiobutton(label=label, value=key, variable=self._var,
                                       command=self._picked)
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height()
        self._menu.tk_popup(x, y)

    def _picked(self):
        self._render()
        self._on_pick(self._var.get())
