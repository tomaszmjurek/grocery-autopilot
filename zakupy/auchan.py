"""Obsługa sklepu zakupy.auchan.pl przez Playwright.

Selektory strony są w jednym miejscu (sekcja SELEKTORY) – gdy sklep zmieni układ strony, poprawiasz tylko tam.
"""
from __future__ import annotations

import math
import random
import re
import sys
import time
from typing import Callable, TypeVar
from urllib.parse import quote

from playwright.sync_api import (
    BrowserContext,
    Error as PWError,
    Locator,
    Page,
    Playwright,
    TimeoutError as PWTimeout,
)

from zakupy.dobor import choose, find_mapping, parse_weight, within_click_limit
from zakupy.modele import Candidate, Result, ShoppingItem
from zakupy.ustawienia import SCREENSHOT_DIR, AppConfig, rel

SHOP_URL = "https://zakupy.auchan.pl"
MAX_RESULTS = 6            # ile pierwszych wyników wyszukiwania analizujemy
NAV_TIMEOUT_MS = 30_000
RETRIES = 3

# --- SELEKTORY (jedyne miejsce do poprawek, gdy Auchan zmieni stronę) ------- #
SEARCH_URL = SHOP_URL + "/search?q="
SEL_CARD = ".product-card-container"
SEL_TITLE = '[data-test="fop-title"], h3'
SEL_SIZE = '[data-test="fop-size"]'
# ten sam przycisk to "Dodaj", a po pierwszym kliknięciu "Zwiększ ilość" (+)
SEL_ADD = '[data-synthetics="add-button"]'
SEL_COOKIES = 'button:has-text("Akceptuję"), button:has-text("Zaakceptuj"), button:has-text("Zgadzam się")'
SEL_POPUP = '[role="dialog"]:visible, [aria-modal="true"]:visible, [class*="modal" i]:visible, [data-testid*="popup" i]:visible'
SEL_POPUP_CLOSE = (
    'button[aria-label*="Zamknij" i], button[aria-label*="close" i], [data-testid*="close" i], '
    'button:has-text("Zamknij"), button:has-text("Nie, dziękuję"), button:has-text("Później"), '
    'button:has-text("×"), button:has-text("✕")'
)
SEL_LOGIN = 'a:has-text("Zaloguj"), button:has-text("Zaloguj")'

T = TypeVar("T")


# --------------------------------------------------------------------------- #
# NARZĘDZIA
# --------------------------------------------------------------------------- #
def pause(lo: float = 0.5, hi: float = 1.5) -> None:
    """Krótka przerwa między akcjami.

    Daje stronie (SPA) czas na doładowanie wyników i odświeżenie koszyka po kliknięciu
    oraz utrzymuje tempo zbliżone do ręcznych zakupów, żeby nie obciążać serwisu sklepu.
    """
    time.sleep(random.uniform(lo, hi))


def with_retry(fn: Callable[[], T], what: str, attempts: int = RETRIES) -> T:
    """Wywołuje fn(); przy błędzie/timeoucie ponawia z rosnącą przerwą."""
    last: Exception | None = None
    for i in range(1, attempts + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001
            last = exc
            print(f"   ! {what}: próba {i}/{attempts} nieudana ({type(exc).__name__})")
            time.sleep(2 * i)
    assert last is not None
    raise last


def screenshot(page: Page, label: str) -> None:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^\w-]+", "_", label)[:50]
    path = SCREENSHOT_DIR / f"{int(time.time())}_{safe}.png"
    page.screenshot(path=str(path), full_page=True)
    print(f"   zrzut ekranu: {rel(path)}")


# --------------------------------------------------------------------------- #
# PRZEGLĄDARKA I SESJA
# --------------------------------------------------------------------------- #
def launch_browser(pw: Playwright, cfg: AppConfig) -> BrowserContext:
    """Uruchamia przeglądarkę z trwałym profilem (sesja logowania, adres dostawy)."""
    options: dict = {"headless": False, "viewport": {"width": 1366, "height": 900}, "locale": "pl-PL"}
    if cfg.browser == "chrome":
        options["channel"] = "chrome"  # zainstalowany Google Chrome; "chromium" = przeglądarka z Playwrighta
    cfg.profile_dir.parent.mkdir(parents=True, exist_ok=True)
    try:
        return pw.chromium.launch_persistent_context(str(cfg.profile_dir), **options)
    except PWError as exc:
        if cfg.browser == "chrome":
            hint = 'Zainstaluj Google Chrome albo ustaw "browser": "chromium" w config.json.'
        else:
            python = r".venv\Scripts\python" if cfg.os_name == "windows" else ".venv/bin/python"
            hint = f"Zainstaluj przeglądarkę Playwrighta: {python} -m playwright install chromium"
        sys.exit(
            f"Nie udało się uruchomić przeglądarki ({cfg.browser}): {str(exc).splitlines()[0]}\n"
            f"{hint}\nJeśli okno przeglądarki z tym profilem jest już otwarte, zamknij je i spróbuj ponownie."
        )


def dismiss_cookies(page: Page) -> None:
    try:
        btn = page.locator(SEL_COOKIES).first
        if btn.is_visible(timeout=1500):
            btn.click()
            pause()
    except Exception:  # noqa: BLE001 - baner opcjonalny
        pass


def dismiss_popups(page: Page) -> bool:
    """Zamyka okienka (kupony, newsletter, cookies) zasłaniające stronę. Zwraca True, jeśli coś zamknięto."""
    closed = False
    for _ in range(3):  # może być kilka okienek jedno po drugim
        dialog = page.locator(SEL_POPUP)
        try:
            if dialog.count() == 0 or not dialog.first.is_visible(timeout=500):
                break
        except Exception:  # noqa: BLE001
            break
        btn = dialog.first.locator(SEL_POPUP_CLOSE).first
        try:
            if btn.count() and btn.is_visible():
                btn.click(timeout=2000)
            else:
                page.keyboard.press("Escape")
            closed = True
            pause(0.4, 0.9)
        except Exception:  # noqa: BLE001
            page.keyboard.press("Escape")
            break
    if closed:
        print("   (zamknięto okienko)")
    dismiss_cookies(page)
    return closed


def ensure_logged_in(page: Page, force: bool = False) -> None:
    """Pierwsze uruchomienie (lub --login): poproś o ręczne zalogowanie i ustawienie adresu."""
    with_retry(lambda: page.goto(SHOP_URL, wait_until="domcontentloaded", timeout=NAV_TIMEOUT_MS), "otwarcie sklepu")
    pause(1.5, 2.5)
    dismiss_cookies(page)
    try:
        needs_login = page.locator(SEL_LOGIN).first.is_visible(timeout=3000)
    except Exception:  # noqa: BLE001
        needs_login = False
    if needs_login or force:
        input("Zaloguj się w oknie przeglądarki, ustaw swój adres dostawy "
              "i naciśnij ENTER w terminalu, aby kontynuować...")


# --------------------------------------------------------------------------- #
# WYSZUKIWANIE I KOSZYK
# --------------------------------------------------------------------------- #
def search(page: Page, query: str) -> None:
    """Otwiera wyniki wyszukiwania (/search?q=...) i czeka na karty produktów."""
    def run() -> None:
        page.goto(SEARCH_URL + quote(query), wait_until="domcontentloaded", timeout=NAV_TIMEOUT_MS)
        try:
            page.wait_for_selector(f"{SEL_CARD} {SEL_ADD}", timeout=15_000)
        except PWTimeout:
            dismiss_popups(page)  # okienko mogło zasłaniać wyniki; brak wyników obsługuje process_item

    with_retry(run, f"wyszukiwanie '{query}'")
    pause()


def collect_candidates(page: Page) -> list[Candidate]:
    cards = page.locator(SEL_CARD)
    out: list[Candidate] = []
    seen: set[str] = set()
    for i in range(min(cards.count(), MAX_RESULTS * 3)):  # zapas na duplikaty/zagnieżdżenia
        card = cards.nth(i)
        try:
            if card.locator(SEL_ADD).count() == 0:
                continue  # niedostępny lub nie jest kartą produktu
            title_loc = card.locator(SEL_TITLE).first
            title = (title_loc.inner_text(timeout=2000) if title_loc.count() else card.inner_text(timeout=2000)).strip()
            title = " ".join(title.split())
            full_text = " ".join(card.inner_text(timeout=2000).split())
            size_loc = card.locator(SEL_SIZE).first
            size_text = size_loc.inner_text(timeout=1000) if size_loc.count() else ""
        except Exception:  # noqa: BLE001
            continue
        if not title or title in seen:
            continue
        seen.add(title)
        weight = parse_weight(size_text) or parse_weight(title)
        by_weight = weight is None and bool(re.search(r"/\s*kg|za\s*1\s*kg|zł\s*/\s*kg", full_text, re.I))
        out.append(Candidate(card, title, weight, by_weight))
        if len(out) >= MAX_RESULTS:
            break
    return out


def add_to_cart(card: Locator, clicks: int) -> None:
    """Klika 'Dodaj', a następnie '+' (lub ponownie 'Dodaj') do osiągnięcia liczby sztuk."""
    add = card.locator(SEL_ADD).first
    add.scroll_into_view_if_needed()
    try:
        add.click(timeout=8000)
    except PWTimeout:
        dismiss_popups(card.page)  # przycisk zwykle zasłania okienko
        add.click(timeout=8000)
    for _ in range(clicks - 1):
        pause(0.4, 0.9)
        add.click(timeout=5000)


def process_url(page: Page, res: Result, url: str, dry_run: bool = False) -> None:
    """Produkt zmapowany na bezpośredni adres URL."""
    with_retry(lambda: page.goto(url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT_MS), "otwarcie URL")
    pause(1, 2)
    dismiss_popups(page)
    h1 = page.locator("h1").first
    title = h1.inner_text(timeout=5000).strip() if h1.count() else url
    weight = parse_weight(title)
    target = res.item.target_weight_g
    clicks = math.ceil(target / weight) if (target and weight) else res.item.quantity
    res.chosen_title, res.chosen_weight, res.clicks = title, weight, max(1, clicks)

    root = page.locator("main").first if page.locator("main").count() else page.locator("body")
    if root.locator(SEL_ADD).count() == 0:
        screenshot(page, res.item.name)
        res.status = "manual"
        res.notes.append("nie znaleziono przycisku dodawania na stronie produktu")
        return
    if within_click_limit(res) and not dry_run:
        add_to_cart(root, res.clicks)


def process_item(page: Page, item: ShoppingItem, mappings: dict[str, str], dry_run: bool = False) -> Result:
    res = Result(item=item, search_phrase=item.name)
    mapped = find_mapping(item.name, mappings)
    if mapped:
        res.is_mapped = True
        res.search_phrase = mapped
        res.notes.append(f"zmapowano z dane/produkty.json -> {mapped}")

    if mapped and mapped.lower().startswith("http"):
        process_url(page, res, mapped, dry_run)
        return res

    search(page, res.search_phrase)
    dismiss_popups(page)
    cands = collect_candidates(page)
    if not cands and dismiss_popups(page):  # okienko mogło wyskoczyć po wyszukaniu
        cands = collect_candidates(page)
    if not cands:
        screenshot(page, item.name)
        res.status = "missing"
        res.notes.append("brak wyników lub brak przycisku dodawania")
        return res

    chosen, clicks, notes = choose(cands, item.target_weight_g, item.quantity)
    res.chosen_title, res.chosen_weight, res.clicks = chosen.title, chosen.weight, clicks
    res.notes += notes
    if item.ambiguous and not res.is_mapped:
        res.notes.append("fraza niejednoznaczna – zdefiniuj w dane/produkty.json")
    if any(n.startswith("[DO SPRAWDZENIA") for n in notes) or (item.ambiguous and not res.is_mapped):
        res.status = "manual"

    if within_click_limit(res) and not dry_run:
        pause()
        add_to_cart(chosen.card, clicks)
    return res
