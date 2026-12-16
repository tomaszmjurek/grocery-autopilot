"""Lista zakupów z Cookidoo -> koszyk Auchan (zakupy.auchan.pl).

Przepływ:
  dane/lista.txt + dane/produkty.json --(gemini)--> ustrukturyzowana lista
  --(auchan, Playwright)--> wyszukanie, dobór gramatury (dobor), dodanie do koszyka
  --(raport)--> wyniki/raport.txt

Moduły:
  cli         – argumenty i przebieg programu
  ustawienia  – ścieżki, config.json (system, przeglądarka)
  modele      – struktury danych
  gemini      – porządkowanie listy przez Gemini (z cache)
  dobor       – parsowanie gramatury, mapowania, wybór produktu i liczby sztuk (bez przeglądarki)
  auchan      – selektory i obsługa strony sklepu
  raport      – raport końcowy
"""
import sys

if sys.version_info < (3, 11):
    sys.exit(f"Wymagany Python 3.11+ (uruchomiono {sys.version.split()[0]}). Patrz sekcja Instalacja w README.md.")
