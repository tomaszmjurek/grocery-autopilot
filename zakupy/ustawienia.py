"""Ścieżki projektu i ustawienia z config.json."""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_FILE = BASE_DIR / "config.json"
ENV_FILE = BASE_DIR / ".env"

DANE_DIR = BASE_DIR / "dane"                 # pliki edytowane przez użytkownika
LIST_FILE = DANE_DIR / "lista.txt"
MAPPING_FILE = DANE_DIR / "produkty.json"

WYNIKI_DIR = BASE_DIR / "wyniki"             # wynik ostatniego uruchomienia
REPORT_FILE = WYNIKI_DIR / "raport.txt"
SCREENSHOT_DIR = WYNIKI_DIR / "zrzuty"

STAN_DIR = BASE_DIR / ".stan"                # dane robocze aplikacji
PROFILE_DIR = STAN_DIR / "auchan_profile"
CACHE_FILE = STAN_DIR / "cache_lista.json"

SUPPORTED_OS = ("macos", "windows")
OS_AUTO = "auto"
SUPPORTED_BROWSERS = ("chrome", "chromium")
DEFAULT_BROWSER = "chrome"


def rel(path: Path) -> str:
    """Ścieżka względem folderu projektu – do komunikatów."""
    try:
        return path.relative_to(BASE_DIR).as_posix()
    except ValueError:
        return str(path)


@dataclass(frozen=True)
class AppConfig:
    os_name: str   # macos | windows (po rozwiązaniu "auto")
    browser: str   # chrome | chromium

    @property
    def profile_dir(self) -> Path:
        # Osobny profil dla każdej przeglądarki: profil zapisany przez nowszego Chrome
        # nie musi otworzyć się w Chromium z Playwrighta (i odwrotnie).
        return PROFILE_DIR if self.browser == "chrome" else STAN_DIR / f"auchan_profile_{self.browser}"


def detect_os() -> Optional[str]:
    if sys.platform == "darwin":
        return "macos"
    if sys.platform == "win32":
        return "windows"
    return None


def load_config() -> AppConfig:
    """Czyta config.json. Brak pliku lub klucza => "os": "auto" (wykryty system) i domyślna przeglądarka."""
    data: dict = {}
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            sys.exit(f"Błąd w pliku {CONFIG_FILE.name}: {exc}")
        if not isinstance(data, dict):
            sys.exit(f"{CONFIG_FILE.name} musi zawierać obiekt JSON, np. {{\"os\": \"auto\", \"browser\": \"chrome\"}}.")

    detected = detect_os()
    os_setting = str(data.get("os") or OS_AUTO).strip().lower()
    browser = str(data.get("browser") or DEFAULT_BROWSER).strip().lower()

    if os_setting != OS_AUTO and os_setting not in SUPPORTED_OS:
        sys.exit(f"Nieobsługiwana wartość \"os\": '{os_setting}'. "
                 f"Dozwolone w {CONFIG_FILE.name}: {', '.join((OS_AUTO, *SUPPORTED_OS))}.")
    if detected is None:
        sys.exit(f"Nieobsługiwany system '{sys.platform}'. Obsługiwane: {', '.join(SUPPORTED_OS)}.")
    os_name = detected if os_setting == OS_AUTO else os_setting
    if os_name != detected:
        sys.exit(f"{CONFIG_FILE.name}: \"os\": \"{os_name}\", ale skrypt działa na systemie {detected}. "
                 f"Popraw wartość \"os\".")
    if browser not in SUPPORTED_BROWSERS:
        sys.exit(f"Nieobsługiwana przeglądarka '{browser}'. "
                 f"Dozwolone wartości \"browser\" w {CONFIG_FILE.name}: {', '.join(SUPPORTED_BROWSERS)}.")
    return AppConfig(os_name=os_name, browser=browser)


def setup_console(cfg: AppConfig) -> None:
    """Windows: przy przekierowaniu wyjścia lub konsoli w cp852/cp1250 znaki spoza strony kodowej
    (np. '→', '—', nazwy produktów) kończyłyby się UnicodeEncodeError. Wymuszamy UTF-8."""
    if cfg.os_name != "windows":
        return
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8", errors="replace")
