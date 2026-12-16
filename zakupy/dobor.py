"""Dobór produktu: parsowanie gramatury, mapowania użytkownika, wybór opakowania i liczby sztuk.

Moduł nie korzysta z przeglądarki – cała logika decyzji jest tu i jest testowana jednostkowo.
"""
from __future__ import annotations

import json
import math
import re
from typing import Optional

from zakupy.modele import Candidate, Result
from zakupy.ustawienia import MAPPING_FILE

MAX_CLICKS = 10            # więcej sztuk jednego produktu => nie dodajemy, pozycja do ręcznego sprawdzenia

_NUM = r"(\d+(?:[.,]\d+)?)"
_UNIT = r"(kg|ml|g|l)(?!\w)"
_MULTI_RE = re.compile(rf"(\d+)\s*[x×]\s*{_NUM}\s*{_UNIT}", re.I)
_SINGLE_RE = re.compile(rf"{_NUM}\s*{_UNIT}", re.I)


def parse_weight(text: str) -> Optional[float]:
    """Zwraca wagę/objętość w g lub ml (ml traktujemy jak g) albo None.

    Obsługuje: 400 g, 0,5 kg, 500ml, 1 l, 6 x 1,5 l.
    """
    def to_base(num: str, unit: str) -> float:
        value = float(num.replace(",", "."))
        return value * 1000 if unit.lower() in ("kg", "l") else value

    m = _MULTI_RE.search(text)
    if m:
        return int(m.group(1)) * to_base(m.group(2), m.group(3))
    m = _SINGLE_RE.search(text)
    if m:
        return to_base(m.group(1), m.group(2))
    return None


def load_mappings() -> dict[str, str]:
    if not MAPPING_FILE.exists():
        return {}
    data = json.loads(MAPPING_FILE.read_text(encoding="utf-8"))
    return {k.strip().lower(): str(v).strip() for k, v in data.items() if not k.startswith("_")}


def find_mapping(name: str, mappings: dict[str, str]) -> Optional[str]:
    """Dopasowanie bez rozróżniania wielkości liter: klucz zawarty w nazwie (lub odwrotnie)."""
    low = name.lower()
    # najdłuższe klucze najpierw – bardziej szczegółowe wygrywa
    for key in sorted(mappings, key=len, reverse=True):
        if key in low or low in key:
            return mappings[key]
    return None


def choose(cands: list[Candidate], target: Optional[float], quantity: int = 1) -> tuple[Candidate, int, list[str]]:
    """Dobór produktu i liczby sztuk.

    Bez wagi: pierwszy wynik x quantity. Z wagą: najmniejsze opakowanie, które wystarcza;
    gdy żadne nie wystarcza – największe dostępne x tyle, ile trzeba (zaokrąglenie w górę).
    Zwraca (wybór, liczba kliknięć, uwagi).
    """
    notes: list[str] = []
    if target is None:
        return cands[0], quantity, notes

    weighed = [c for c in cands if c.weight]
    if not weighed:
        c = cands[0]
        if c.by_weight:
            notes.append("produkt na wagę – dodano minimalną jednostkę, sprawdź ilość")
        else:
            notes.append("brak gramatury w wynikach – wybrano pierwszy wynik")
        notes.append("[DO SPRAWDZENIA - BRAK GRAMATURY]")
        return c, 1, notes

    enough = [c for c in weighed if c.weight >= target]
    if enough:
        return min(enough, key=lambda c: c.weight), 1, notes

    best = max(weighed, key=lambda c: c.weight)
    clicks = math.ceil(target / best.weight)
    notes.append(f"{clicks} x {best.weight:g} = {clicks * best.weight:g} (potrzeba {target:g})")
    return best, clicks, notes


def within_click_limit(res: Result) -> bool:
    """Chroni koszyk przed absurdalną liczbą sztuk (np. błędna waga z Gemini). False => nie dodawać."""
    if res.clicks <= MAX_CLICKS:
        return True
    res.status = "manual"
    res.notes.append(f"[DO SPRAWDZENIA - wyliczono {res.clicks} szt., limit {MAX_CLICKS}; nie dodano, dodaj ręcznie]")
    return False
