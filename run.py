import ctypes
import logging
from logging.handlers import RotatingFileHandler

from ducktape.config import DATA_DIR, LOG_FILE, VERSION


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[RotatingFileHandler(LOG_FILE, maxBytes=1_000_000, backupCount=1,
                                      encoding="utf-8")],
    )
    logging.getLogger(__name__).info("Arrancando versión %s", VERSION)
    # Agrupa la ventana con su propio icono en la barra de tareas en vez del de Python.
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DuckTape.App")

    from ducktape.ui import App
    App().mainloop()


if __name__ == "__main__":
    main()
