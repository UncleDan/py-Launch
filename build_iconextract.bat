@echo off
rem ---------------------------------------------------------------------------
rem  py-IconExtract - compilazione in un unico .exe (bytecoded, PyInstaller)
rem
rem  Uso:
rem    build_iconextract.bat          crea dist\py-IconExtract.exe
rem
rem  L'exe estrae le icone di un eseguibile in alternative-icons\<nome>\N.ico:
rem    dist\py-IconExtract.exe C:\percorso\programma.exe
rem
rem  Requisiti: Windows 10 o 11 a 64 bit e Python 3.14 a 64 bit (launcher "py"
rem  di python.org), come build.bat.
rem ---------------------------------------------------------------------------
setlocal EnableExtensions
cd /d "%~dp0"

set "PY=py -3.14"
rem PY_BUILD_PYTHON: interprete alternativo (es. "python" nella GitHub Action)
if defined PY_BUILD_PYTHON set "PY=%PY_BUILD_PYTHON%"
%PY% -c "import sys" >nul 2>&1 || (
    echo [ERRORE] Python 3.14 non trovato ^(serve il launcher "py" di python.org^).
    exit /b 1
)
for /f "delims=" %%A in ('%PY% -c "import struct;print(struct.calcsize('P')*8)"') do set "BITS=%%A"
if not "%BITS%"=="64" (
    echo [ERRORE] Serve Python 3.14 a 64 bit: py-IconExtract non supporta i 32 bit.
    exit /b 1
)
echo Python: %PY%  ^(64 bit^)

set "VENV=.venv-build"
if not exist "%VENV%\Scripts\python.exe" (
    %PY% -m venv "%VENV%" || exit /b 1
)
"%VENV%\Scripts\python.exe" -m pip install --quiet --upgrade pip
"%VENV%\Scripts\python.exe" -m pip install --quiet -r requirements-build.txt || exit /b 1

echo.
echo Test...
"%VENV%\Scripts\python.exe" -m unittest tests.test_py_iconextract -q || (
    echo [ERRORE] Test falliti: compilazione annullata.
    exit /b 1
)

echo.
echo Compilazione di py-IconExtract.exe...
"%VENV%\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --console --noupx ^
    --name "py-IconExtract" --icon "%CD%\icon\default.ico" ^
    --version-file "%CD%\version_info_iconextract.txt" ^
    --distpath "%CD%\dist" --workpath "%CD%\build" --specpath "%CD%\build" ^
    py_iconextract.py || exit /b 1

echo.
echo Fatto: "%CD%\dist\py-IconExtract.exe"
endlocal
