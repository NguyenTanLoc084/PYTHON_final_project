@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ===================================================
echo   MatchData LIVE - 4 Giai VDQG Chau Au 2026/27
echo ===================================================

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Dang tao moi truong ao .venv...
    py -3.11 -m venv .venv 2>nul || python -m venv .venv
)

echo [2/3] Dang kiem tra thu vien...
.venv\Scripts\python.exe -m pip install -q -r requirements.txt

echo [3/3] Dang mo giao dien Streamlit tai http://localhost:8501 ...
.venv\Scripts\python.exe -m streamlit run app.py
pause
