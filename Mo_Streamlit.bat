@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
py -3.12 -m venv .venv || python -m venv .venv || goto error
:install
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto error
".venv\Scripts\python.exe" -m streamlit run app.py --server.address localhost
if errorlevel 1 goto error
exit /b 0
:error
echo Kiem tra Python 3.12, ket noi Internet va thong bao o tren.
pause
