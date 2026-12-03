@echo off
setlocal
REM Build Windows single-file executable dist\IQ_AP.exe using PyInstaller
cd /d "%~dp0\.."

if not exist ".venv\Scripts\python.exe" (
    echo [IQ_AP] Creating virtual environment...
    python -m venv .venv
)

call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -e ".[dev]"

echo [IQ_AP] Building Windows single-file executable...
pyinstaller --clean --noconfirm build\iq_ap.spec

echo [IQ_AP] Done! Output: dist\IQ_AP.exe
endlocal
