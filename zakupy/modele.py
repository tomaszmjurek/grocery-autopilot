"""Struktury danych."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

from pydantic import BaseModel, field_validator

if TYPE_CHECKING:
    from playwright.sync_api import Locator


class ShoppingItem(BaseModel):
    """Pozycja listy zakupów – struktura zwracana przez Gemini."""
    original: str                          # oryginalna linia z listy
    name: str                              # nazwa w mianowniku, do wyszukiwarki
    quantity: int = 1                      # liczba sztuk/opakowań; używana, gdy brak target_weight_g
    target_weight_g: Optional[float] = None  # łączna wymagana waga/objętość (g lub ml)
    ambiguous: bool = False                # true, gdy fraza jest zbyt ogólna (np. "szynka dobra jakość")

    # Walidacja poza schematem JSON (schemat idzie do Gemini) – poprawiamy niepoprawne wartości od modelu.
    @field_validator("quantity", mode="before")
    @classmethod
    def _quantity_at_least_one(cls, v: object) -> int:
        try:
            return max(1, int(v))
        except (TypeError, ValueError):
            return 1

    @field_validator("target_weight_g", mode="before")
    @classmethod
    def _positive_weight(cls, v: object) -> Optional[float]:
        try:
            w = float(v)
        except (TypeError, ValueError):
            return None
        return w if w > 0 else None


@dataclass
class Candidate:
    """Produkt z wyników wyszukiwania."""
    card: Optional[Locator]
    title: str
    weight: Optional[float]
    by_weight: bool           # sprzedawany na wagę (cena za kg), bez gramatury w tytule


@dataclass
class Result:
    """Wynik przetworzenia jednej pozycji listy."""
    item: ShoppingItem
    status: str = "ok"                     # ok | manual | missing
    is_mapped: bool = False
    search_phrase: str = ""
    chosen_title: str = ""
    chosen_weight: Optional[float] = None
    clicks: int = 1
    notes: list[str] = field(default_factory=list)
