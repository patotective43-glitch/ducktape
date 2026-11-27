import os
from pathlib import Path

APP_NAME = "DuckTape"
VERSION = "1.0.0"

# Repo de GitHub donde se publican las versiones. La app consulta su última
# release para saber si hay actualización.
GITHUB_REPO = "patotective43-glitch/ducktape"

DATA_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / APP_NAME
BIN_DIR = DATA_DIR / "bin"
TEMP_DIR = DATA_DIR / "tmp"
LOG_FILE = DATA_DIR / "registro.txt"
SETTINGS_FILE = DATA_DIR / "ajustes.json"

USER_AGENT = f"{APP_NAME}/{VERSION}"
