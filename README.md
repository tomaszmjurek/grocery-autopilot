# Lista zakupów → koszyk w Auchan — gotowy do zamówienia

Skrypt zamienia listę zakupów np. z Cookidoo na produkty w koszyku zakupy.auchan.pl. Nie składa zamówienia –
kończy na koszyku, który przeglądasz i opłacasz sam.

## Struktura projektu

```
zamow.py, zamow.command, zamow.bat   uruchamianie (terminal / dwuklik na macOS / dwuklik na Windows)
config.json                          ustawienia: system i przeglądarka (wzór: config.example.json)
.env                                 klucz Gemini (wzór: .env.example)

dane/        TO EDYTUJESZ: lista.txt (lista np. skopiowana z Cookidoo), produkty.json (ulubione produkty do znajdywania przez algorytm)
wyniki/      wynik ostatniego uruchomienia: raport.txt, zrzuty/ (zrzuty ekranu błędów)
.stan/       dane robocze aplikacji: sesja przeglądarki (logowanie, adres), cache Gemini. Trzymane tylko lokalnie na Twoim komputerze.

zakupy/      kod aplikacji (pakiet Pythona)
tests/       testy
```

Do repozytorium trafiają tylko kod i wzory (`*.example.*`). `config.json`, `.env`, pliki w `dane/`
oraz całe `wyniki/` i `.stan/` są lokalne. Usunięcie `.stan/` = wylogowanie i wyczyszczenie cache.

## Instalacja (jednorazowo)

Wymagany Python 3.11+ (testowany na 3.13, patrz `.python-version`). Wszystkie polecenia wykonuj w folderze projektu.

### macOS (Terminal)

Zainstaluj Python 3.13 jednym ze sposobów:
`brew install python@3.13` albo `uv python install 3.13`.

```bash
python3.13 -m venv .venv        # przy uv: uv venv --seed --python 3.13 .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
cp config.example.json config.json
cp dane/lista.example.txt dane/lista.txt
cp dane/produkty.example.json dane/produkty.json
```

### Windows (Wiersz polecenia / PowerShell)

Zainstaluj Python 3.13 z python.org (zaznacz „Add python.exe to PATH”).

```bat
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
copy config.example.json config.json
copy dane\lista.example.txt dane\lista.txt
copy dane\produkty.example.json dane\produkty.json
```

## Ustawienia (`config.json`)

```json
{
  "os": "auto",
  "browser": "chrome"
}
```

| Klucz     | Wartości                      | Znaczenie |
|-----------|-------------------------------|-----------|
| `os`      | `auto`, `macos`, `windows`    | `auto` (domyślnie) – system wykrywany automatycznie. Wartość jawna musi zgadzać się z faktycznym systemem. |
| `browser` | `chrome`, `chromium`          | `chrome` – zainstalowany Google Chrome (zalecane jeśli już korzystasz). `chromium` – przeglądarka dostarczana przez Playwright. |

Dla `"browser": "chromium"` zainstaluj ją jednorazowo:

- macOS: `.venv/bin/python -m playwright install chromium`
- Windows: `.venv\Scripts\python -m playwright install chromium`

Każda przeglądarka ma własny profil (`.stan/auchan_profile/` dla Chrome, `.stan/auchan_profile_chromium/`
dla Chromium), więc po zmianie przeglądarki trzeba zalogować się ponownie.

Brak `config.json` (lub brak klucza) = `"os": "auto"` i `"browser": "chrome"`.

## Klucz Gemini (darmowy)

1. Wejdź na https://aistudio.google.com/apikey i zaloguj się kontem Google.
2. Kliknij **Create API key** i skopiuj klucz.
3. Wklej go do pliku `.env` w miejsce `GEMINI_API_KEY=...`.

Lista zakupów jest wysyłana do Google Gemini. W darmowym planie Google może wykorzystywać przesłane dane. Operacje na liście są proste, więc korzystamy z podstawowych modeli.

## Użycie

1. Wklej listę zakupów do `dane/lista.txt`.
2. W `dane/produkty.json` zdefiniuj ulubione produkty (nazwa do wyszukania lub pełny URL zaczynający się od `http`). Możesz to zrobić po pierwszym uruchomieniu - skrypt podpowie co uzupełnić.
3. Uruchom:
   - macOS: `.venv/bin/python zamow.py` (albo dwuklik na `zamow.command`)
   - Windows: `.venv\Scripts\python zamow.py` (albo dwuklik na `zamow.bat`)
4. Przy pierwszym uruchomieniu zaloguj się w oknie przeglądarki, ustaw swój adres dostawy i naciśnij ENTER w terminalu. Sesja zapisze się w `.stan/`.
5. Po zakończeniu sprawdź `wyniki/raport.txt` oraz koszyk w przeglądarce. Sekcja „SZABLON” w raporcie to gotowe wpisy do `dane/produkty.json`, żeby w przyszłości program dobierał produkty bardziej dopasowane do Ciebie. Po pierwszym uruchomieniu możesz uzupełnić produkty o swoje ulubione (np. konkretny ketchup), wyczyścić koszyk i uruchomić program ponownie z tą samą listą zakupów.

Opcje:

| Opcja       | Działanie |
|-------------|-----------|
| `--dry-run` | Tryb testowy: wyszukuje i dobiera produkty, zapisuje raport, ale **nic nie dodaje do koszyka**. Dobre do sprawdzenia nowej listy lub mapowań. |
| `--login`   | Wymusza ręczne logowanie i ustawienie adresu dostawy. |

Opcje działają też z `zamow.command` / `zamow.bat` uruchamianymi z terminala, np. `./zamow.command --dry-run`.

### Jak dobierana jest ilość

- Pozycja z wagą (np. „400 g szpinaku”): najmniejsze opakowanie, które wystarcza. Gdy żadne nie wystarcza –
  największe dostępne w odpowiedniej liczbie sztuk (3 x 150 g). Duże opakowanie przy małej potrzebie
  (1 kg mąki na 110 g) jest normalne – reszta zostaje na kolejne przepisy.
- Pozycja bez wagi (np. „3 cytryny”): pierwszy wynik wyszukiwania w podanej liczbie sztuk.
- Bezpiecznik: jeśli wyliczona liczba sztuk jednego produktu przekracza 10 (`MAX_CLICKS` w `zakupy/dobor.py`),
  produkt nie jest dodawany i trafia do sekcji „DO SPRAWDZENIA”.

Zrzuty ekranu błędów (tylko gdy nie znaleziono produktu lub przycisku dodawania) trafiają do `wyniki/zrzuty/`.

Gemini nie jest pytane ponownie, jeśli lista i mapowania się nie zmieniły (cache w `.stan/cache_lista.json`).

## Testy

```bash
.venv/bin/python -m pip install -r requirements-dev.txt     # Windows: .venv\Scripts\python ...
.venv/bin/python -m pytest
```

Testy nie uruchamiają przeglądarki ani Gemini – sprawdzają parsowanie gramatury, dobór opakowań, mapowania,
raport, `config.json` i układ folderów. Testy oznaczone `xfail` opisują znane luki – po ich naprawieniu
test zacznie przechodzić i trzeba zdjąć oznaczenie. GitHub Actions (`.github/workflows/tests.yml`) uruchamia je na Windows i macOS
przy każdym pushu i pull requeście. Gdy job macOS nie przejdzie (np. GitHub nie przydzieli runnera macOS),
te same testy uruchamiają się na Ubuntu – testy nie zależą od systemu, więc sprawdzają to samo.

### Test live selektorów Auchan

`tests/test_selektory_live.py` (znacznik `live`) otwiera na żywo zakupy.auchan.pl w świeżej, niezalogowanej
przeglądarce i sprawdza, czy selektory używane przez aplikację nadal działają: dla 3 zapytań (mleko, mąka pszenna,
masło) `collect_candidates` musi zwrócić produkty z tytułem, przyciskiem „dodaj” i choć jedną rozpoznaną gramaturą,
a na stronie głównej musi być widoczny przycisk logowania. Test tylko czyta – niczego nie klika w koszyku
i się nie loguje. Zwykłe `pytest` go pomija.

```bash
PLAYWRIGHT_CHANNEL=chrome .venv/bin/python -m pytest -m live -v   # lokalnie z zainstalowanym Chrome
```

Workflow `.github/workflows/selektory.yml` uruchamia go codziennie (ok. 6:00) oraz ręcznie przyciskiem „Run workflow”
w zakładce Actions. Przy błędzie zrzuty ekranu trafiają do artefaktu `zrzuty` (też lokalnie: `wyniki/zrzuty/live_*.png`).
Jeśli sklep zablokuje zapytanie (strona antybotowa, 403), test zgłasza to wprost jako BLOKADĘ – to nie znaczy,
że selektory się zmieniły; wtedy sprawdź ręcznie lub spróbuj ponownie. GitHub wyłącza zaplanowane workflowy
po 60 dniach bez aktywności w repozytorium – trzeba je wtedy włączyć ponownie w zakładce Actions.

## Uruchamianie jednym kliknięciem z Pulpitu

### macOS

W folderze projektu:

```bash
chmod +x zamow.command
ln -s "$PWD/zamow.command" ~/Desktop/Zamow-Auchan.command
```

Przy pierwszym dwukliknięciu macOS może zapytać o zgodę (Ustawienia → Prywatność i ochrona → „Otwórz mimo to”).

### Windows

Prawy przycisk na `zamow.bat` → **Wyślij do** → **Pulpit (utwórz skrót)**. Przy pierwszym uruchomieniu
Windows SmartScreen może wyświetlić ostrzeżenie – wybierz „Więcej informacji” → „Uruchom mimo to”.

## Gdy Auchan zmieni stronę

Wszystkie selektory są w sekcji `SELEKTORY` na górze `zakupy/auchan.py` (`SEL_*`). Popraw tam, nie w logice.

## Kod (`zakupy/`)

| Moduł           | Odpowiada za |
|-----------------|--------------|
| `cli.py`        | argumenty (`--dry-run`, `--login`) i przebieg programu |
| `ustawienia.py` | ścieżki folderów i `config.json` |
| `modele.py`     | struktury danych (pozycja listy, kandydat, wynik) |
| `gemini.py`     | porządkowanie listy przez Gemini, cache |
| `dobor.py`      | gramatura, mapowania, wybór opakowania i liczby sztuk – bez przeglądarki, w pełni testowane |
| `auchan.py`     | selektory i obsługa strony sklepu (Playwright) |
| `raport.py`     | raport końcowy |

Uruchomienie bez `zamow.py`: `python -m zakupy` (z folderu projektu).

## Zastrzeżenie

Projekt prywatny, niezwiązany z Auchan ani z Vorwerk (Cookidoo). Działa na Twoim własnym koncie, w tempie
zbliżonym do ręcznych zakupów i nie składa zamówień. Korzystasz na własną odpowiedzialność – sprawdź regulamin
sklepu internetowego.
