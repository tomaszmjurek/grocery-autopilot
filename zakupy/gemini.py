"""Porządkowanie surowej listy z Cookidoo przez Gemini (z cache wyniku)."""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time

from zakupy.modele import ShoppingItem
from zakupy.ustawienia import CACHE_FILE, rel

# Modele próbowane po kolei (przy przeciążeniu lub niedostępności – następny).
# Nadpisanie w .env: GEMINI_MODEL=model1,model2
DEFAULT_GEMINI_MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3.1-flash-lite", "gemini-flash-lite-latest"]
ATTEMPTS_PER_MODEL = 4

PROMPT = """Jesteś asystentem porządkującym listę zakupów z aplikacji Cookidoo dla polskiego sklepu internetowego.
Zwróć listę obiektów JSON zgodną ze schematem. Zasady:
1. Ignoruj nagłówki kategorii w nawiasach kwadratowych [...] i puste linie.
2. Pole "name": nazwa produktu w MIANOWNIKU liczby pojedynczej lub handlowej, nadająca się do wyszukiwarki sklepu
   (np. "mąki pszennej" -> "mąka pszenna", "oleju sezamowego" -> "olej sezamowy",
   "liści szpinaku baby, świeżych" -> "szpinak baby"). Usuwaj zbędne przymiotniki ("świeżego", "suchego"),
   jeśli utrudniają wyszukiwanie. Zachowaj istotne cechy (np. "mrożone", "bio", "trzcinowy").
3. Przedziały (np. "45 - 65 g", "12 - 14 ząbki") -> zawsze GÓRNA wartość.
4. Przeliczaj miary kuchenne i sztuki na jednostki handlowe:
   - "12 - 14 ząbki czosnku" -> name "czosnek", quantity 1, target_weight_g null
   - "8 jajek" -> name "jajka 10 szt.", quantity 1, target_weight_g null
   - "1 ½ łyżki ziaren sezamu, białego" -> name "sezam biały", target_weight_g 50
   Dla pozostałych miar kuchennych (łyżka, łyżeczka, szczypta, ząbek) wybierz rozsądną wagę handlową opakowania.
5. "target_weight_g" = ŁĄCZNA potrzebna waga w gramach (ml traktuj jak g, 1 l = 1000),
   np. "2 x 400 g pomidorów z puszki" -> target_weight_g 800, quantity 1.
   Jeśli waga jest w nazwie (np. "Kurczak 500g"), wyciągnij ją do target_weight_g i usuń z name.
   "quantity" = liczba sztuk/opakowań, gdy NIE ma wagi, np. "3 cytryny" -> name "cytryna", quantity 3,
   target_weight_g null. Produkty bez ilości i wagi (np. "Muszynianka", "Ogórek bio"): quantity 1, target_weight_g null.
6. "original" = dokładna oryginalna linia. "ambiguous" = true, gdy fraza jest zbyt ogólna lub zawiera
   subiektywny dopisek (np. "Szynka (dobra jakość)", "Porcja rosołowa"); w "name" zostaw samą bazę ("szynka").
7. Poniżej mapowania preferowanych produktów użytkownika (klucz -> produkt). Informacyjnie, NIE zmieniaj
   przez nie pola "name" – mapowanie zastosuje kod.

MAPOWANIA:
{mappings}

LISTA ZAKUPÓW:
{shopping_list}
"""


def parse_list_with_gemini(raw_list: str, mappings: dict[str, str]) -> list[ShoppingItem]:
    from google import genai
    from google.genai import types

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        sys.exit("Brak GEMINI_API_KEY – uzupełnij plik .env (patrz .env.example).")

    client = genai.Client(api_key=api_key)
    prompt = PROMPT.format(mappings=json.dumps(mappings, ensure_ascii=False, indent=2), shopping_list=raw_list)

    # ta sama lista + mapowania + prompt => wynik z cache (usuń plik cache, by wymusić ponowne zapytanie)
    key = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    if CACHE_FILE.exists():
        try:
            cached = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
            if cached.get("key") == key:
                print(f"   (użyto zapamiętanego wyniku z {rel(CACHE_FILE)} – lista bez zmian)")
                return [ShoppingItem.model_validate(d) for d in cached["items"]]
        except Exception:  # noqa: BLE001 - uszkodzony cache = brak cache
            pass

    models = [m.strip() for m in os.getenv("GEMINI_MODEL", "").split(",") if m.strip()] or DEFAULT_GEMINI_MODELS
    last: Exception | None = None
    for model in models:
        for attempt in range(1, ATTEMPTS_PER_MODEL + 1):
            try:
                resp = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=list[ShoppingItem],
                        temperature=0,
                    ),
                )
                items = [ShoppingItem.model_validate(d) for d in json.loads(resp.text)]
                CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
                CACHE_FILE.write_text(
                    json.dumps({"key": key, "items": [i.model_dump() for i in items]}, ensure_ascii=False),
                    encoding="utf-8",
                )
                return items
            except Exception as exc:  # noqa: BLE001
                last = exc
                code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
                transient = code in (429, 500, 502, 503, 504) or code is None
                print(f"   ! Gemini {model}: próba {attempt}/{ATTEMPTS_PER_MODEL} nieudana ({code or type(exc).__name__})")
                if not transient:
                    break
                if attempt < ATTEMPTS_PER_MODEL:
                    time.sleep(5 * 2 ** (attempt - 1))
        print("   -> przełączam na kolejny model")
    assert last is not None
    raise last
