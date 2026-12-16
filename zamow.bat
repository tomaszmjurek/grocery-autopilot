@echo off
rem Uruchamianie jednym kliknieciem na Windows (odpowiednik zamow.command).
rem Komunikaty bez polskich znakow - cmd.exe czyta plik .bat w stronie kodowej konsoli.
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Brak srodowiska .venv - wykonaj kroki instalacji z README.md
    pause
    exit /b 1
)

".venv\Scripts\python.exe" zamow.py %*

echo.
echo Gotowe. Nacisnij dowolny klawisz, aby zamknac okno.
pause >nul
