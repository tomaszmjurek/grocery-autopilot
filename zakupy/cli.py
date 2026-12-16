"""Argumenty wiersza poleceń i przebieg programu."""
from __future__ import annotations

import argparse
import sys
from typing import Optional

from dotenv import load_dotenv

from zakupy.dobor import load_mappings
from zakupy.gemini import parse_list_with_gemini
from zakupy.modele import Result
from zakupy.raport import build_report
from zakupy.ustawienia import ENV_FILE, LIST_FILE, REPORT_FILE, load_config, rel, setup_console


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="zamow.py", description="Lista zakupów z Cookidoo -> koszyk Auchan.")
    parser.add_argument("--login", action="store_true",
                        help="wymuś ręczne logowanie i ustawienie adresu dostawy")
    parser.add_argument("--dry-run", action="store_true",
                        help="wyszukaj i dobierz produkty, ale nie dodawaj niczego do koszyka")
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args()
    load_dotenv(ENV_FILE)
    cfg = load_config()
    setup_console(cfg)
    print(f"System: {cfg.os_name}, przeglądarka: {cfg.browser}" + (" | TRYB TESTOWY (--dry-run)" if args.dry_run else ""))
    if not LIST_FILE.exists():
        sys.exit(f"Brak pliku {rel(LIST_FILE)} – skopiuj dane/lista.example.txt jako {rel(LIST_FILE)} i wklej swoją listę.")

    # Playwright importowany dopiero tutaj – błędy konfiguracji i listy pojawiają się bez startu przeglądarki.
    from playwright.sync_api import sync_playwright

    from zakupy.auchan import ensure_logged_in, launch_browser, pause, process_item, screenshot

    mappings = load_mappings()
    print("1/3 Przetwarzanie listy przez Gemini...")
    items = parse_list_with_gemini(LIST_FILE.read_text(encoding="utf-8"), mappings)
    for it in items:
        print(f"   {it.original!r} -> {it.name} | {it.quantity} szt. | {it.target_weight_g} g")

    print("\n2/3 Uruchamianie przeglądarki...")
    results: list[Result] = []
    with sync_playwright() as pw:
        ctx = launch_browser(pw, cfg)
        ctx.set_default_timeout(15_000)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            ensure_logged_in(page, force=args.login)
            print("\n3/3 " + ("Dobieranie produktów (bez dodawania)..." if args.dry_run else "Dodawanie produktów do koszyka..."))
            for n, item in enumerate(items, 1):
                print(f"[{n}/{len(items)}] {item.name}")
                try:
                    results.append(process_item(page, item, mappings, dry_run=args.dry_run))
                except Exception as exc:  # noqa: BLE001 - jeden produkt nie zatrzymuje reszty
                    print(f"   ! błąd: {exc}")
                    try:
                        screenshot(page, item.name)
                    except Exception:  # noqa: BLE001
                        pass
                    r = Result(item=item, status="missing", search_phrase=item.name)
                    r.notes.append(f"błąd: {type(exc).__name__}: {str(exc).splitlines()[0][:120]}")
                    results.append(r)
                pause()
        finally:
            report = build_report(results, dry_run=args.dry_run)
            REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
            REPORT_FILE.write_text(report, encoding="utf-8")
            print("\n" + report)
            print(f"Raport zapisano w {rel(REPORT_FILE)}. Przejrzyj koszyk w przeglądarce, potem naciśnij ENTER.")
            input()
            ctx.close()
