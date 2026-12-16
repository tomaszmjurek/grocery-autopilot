"""Raport końcowy (wyniki/raport.txt)."""
from __future__ import annotations

import json

from zakupy.modele import Result


def build_report(results: list[Result], dry_run: bool = False) -> str:
    ok = [r for r in results if r.status == "ok"]
    manual = [r for r in results if r.status == "manual"]
    missing = [r for r in results if r.status == "missing"]
    L: list[str] = ["=" * 70, "RAPORT – Lista zakupów -> Auchan", "=" * 70, ""]
    if dry_run:
        L += ["TRYB TESTOWY (--dry-run): nic nie dodano do koszyka, poniżej produkty, które zostałyby dodane.", ""]
    added = "WYBRANE" if dry_run else "DODANE"

    def line(r: Result) -> str:
        w = f" [{r.chosen_weight:g} g/ml]" if r.chosen_weight else ""
        qty = f" x{r.clicks}" if r.clicks > 1 else ""
        note = f"  ({'; '.join(r.notes)})" if r.notes else ""
        return f"- {r.item.original!r} -> {r.chosen_title or '—'}{w}{qty}{note}"

    L.append(f"{added} POPRAWNIE ({len(ok)}):")
    L += [line(r) for r in ok] or ["- brak"]
    L += ["", f"{added}, ALE DO SPRAWDZENIA ({len(manual)}):"]
    L += [line(r) for r in manual] or ["- brak"]
    L += ["", f"NIEDOSTĘPNE / BŁĘDY ({len(missing)}):"]
    L += [f"- {r.item.original!r} (szukano: {r.search_phrase}) – {'; '.join(r.notes)}" for r in missing] or ["- brak"]

    template = {
        r.item.name.lower(): "WPISZ DOKŁADNĄ NAZWĘ PRODUKTU LUB URL"
        for r in results
        if not r.is_mapped and (r.status != "ok" or r.item.ambiguous)
    }
    L += ["", "SZABLON DO dane/produkty.json (uzupełnij wartości i wklej):",
          json.dumps(template, ensure_ascii=False, indent=2) if template else "{}"]
    return "\n".join(L) + "\n"
