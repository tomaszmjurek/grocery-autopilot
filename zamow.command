#!/bin/bash
# Uruchamianie jednym kliknięciem. Skrypt sam znajduje folder projektu (przez dowiązanie symboliczne).
SRC="${BASH_SOURCE[0]}"
while [ -L "$SRC" ]; do
  DIR="$(cd -P "$(dirname "$SRC")" && pwd)"
  SRC="$(readlink "$SRC")"
  [[ "$SRC" != /* ]] && SRC="$DIR/$SRC"
done
cd -P "$(dirname "$SRC")" || exit 1

source .venv/bin/activate || { echo "Brak środowiska .venv – wykonaj kroki instalacji z README.md"; read -r; exit 1; }
python zamow.py "$@"
echo
echo "Gotowe. Naciśnij ENTER, aby zamknąć okno."
read -r
