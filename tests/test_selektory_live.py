"""Testy „live”: czy selektory, na których opiera się aplikacja, nadal działają na zakupy.auchan.pl.

Tylko odczyt: świeża, niezalogowana przeglądarka, bez klikania „dodaj do koszyka”, logowania i wysyłania formularzy.
Domyślnie pomijane (`pytest` ma `-m 'not live'`); uruchomienie: `pytest -m live -v`.
Maksymalnie 3 zapytania wyszukiwania na przebieg.
"""
import os
import re
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from zakupy.auchan import (
    SEL_ADD, SEL_CARD, SEL_LOGIN, SHOP_URL, collect_candidates, dismiss_popups, search,
)

pytestmark = pytest.mark.live

ZRZUTY = Path("wyniki") / "zrzuty"
ZAPYTANIA = ["mleko", "mąka pszenna", "masło"]
SYGNATURY_BLOKADY = re.compile(
    r"access denied|request blocked|akamai|captcha|are you a robot|verify you are human|"
    r"unusual traffic|just a moment|odmowa dostępu|brak dostępu",
    re.I,
)


@pytest.fixture(scope="module")
def przegladarka():
    with sync_playwright() as pw:
        opcje = {"headless": True}
        kanal = os.environ.get("PLAYWRIGHT_CHANNEL")
        if kanal:
            opcje["channel"] = kanal
        browser = pw.chromium.launch(**opcje)
        yield browser
        browser.close()


@pytest.fixture
def page(przegladarka, request):
    # świeży, nietrwały i niezalogowany kontekst
    context = przegladarka.new_context(locale="pl-PL", viewport={"width": 1366, "height": 900})
    pg = context.new_page()
    yield pg
    rep = getattr(request.node, "rep_call", None)
    if rep is not None and rep.failed:
        try:
            ZRZUTY.mkdir(parents=True, exist_ok=True)
            nazwa = re.sub(r"[^\w-]+", "_", request.node.name).strip("_")
            pg.screenshot(path=str(ZRZUTY / f"live_{nazwa}.png"), full_page=True)
        except Exception:  # noqa: BLE001 - zrzut jest tylko pomocniczy
            pass
    context.close()


def _sprawdz_blokade(page, co: str) -> None:
    """Jeśli nie ma kart produktów, a strona wygląda na wyzwanie antybotowe – zgłoś BLOKADĘ, nie zmianę selektorów."""
    if page.locator(SEL_CARD).count() > 0:
        return
    try:
        tresc = page.content()[:200_000] + " " + page.title()
    except Exception:  # noqa: BLE001
        tresc = ""
    if SYGNATURY_BLOKADY.search(tresc):
        pytest.fail(
            f"SKLEP ZABLOKOWAŁ ZAPYTANIE ({co}) – strona wygląda na wyzwanie antybotowe / odmowę dostępu. "
            "To NIE jest zmiana selektorów; sprawdź ręcznie, czy sklep działa."
        )


@pytest.mark.parametrize("zapytanie", ZAPYTANIA)
def test_wyniki_wyszukiwania(page, zapytanie):
    page.goto(SHOP_URL, wait_until="domcontentloaded", timeout=45_000)
    dismiss_popups(page)
    search(page, zapytanie)
    _sprawdz_blokade(page, f"wyszukiwanie '{zapytanie}'")
    kandydaci = collect_candidates(page)
    assert kandydaci, f"Brak kandydatów dla '{zapytanie}' – prawdopodobnie zmieniły się SEL_CARD/SEL_ADD/SEL_TITLE"
    for k in kandydaci:
        assert k.title.strip(), "Pusty tytuł produktu – zmienił się SEL_TITLE?"
        assert k.card.locator(SEL_ADD).count() > 0, f"Karta '{k.title}' nie zawiera przycisku SEL_ADD"
    assert any(k.weight for k in kandydaci), (
        f"Żaden produkt dla '{zapytanie}' nie ma rozpoznanej gramatury – zmienił się SEL_SIZE lub format gramatury?"
    )


def test_strona_glowna_niezalogowany(page):
    page.goto(SHOP_URL, wait_until="domcontentloaded", timeout=45_000)
    dismiss_popups(page)
    _sprawdz_blokade_glowna(page)
    assert page.locator(SEL_LOGIN).first.is_visible(timeout=10_000), (
        "Nie widać przycisku logowania (SEL_LOGIN) na stronie głównej dla niezalogowanego użytkownika"
    )


def _sprawdz_blokade_glowna(page) -> None:
    try:
        tresc = page.content()[:200_000] + " " + page.title()
    except Exception:  # noqa: BLE001
        return
    if page.locator(SEL_LOGIN).count() == 0 and SYGNATURY_BLOKADY.search(tresc):
        pytest.fail("SKLEP ZABLOKOWAŁ ZAPYTANIE (strona główna) – to NIE jest zmiana selektorów.")
