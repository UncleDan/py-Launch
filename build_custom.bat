@echo off
rem ---------------------------------------------------------------------------
rem  py-Launch - build personalizzato per un programma (come i launcher wPP)
rem
rem  Uso:
rem    build_custom.bat <programma.exe | cartella progetto> [opzioni]
rem
rem  Esempi (da Documents\GitHub\py-Launch):
rem    build_custom.bat C:\X\Bin\VideoLAN\vlc.exe     crea ..\py-Software\py-VideoLAN e compila
rem    build_custom.bat ..\py-Software\py-VideoLAN\   ricompila un progetto esistente
rem    build_custom.bat ..\py-Software\py-VideoLAN --with-bin --bin C:\X\Bin\VideoLAN
rem
rem  Opzioni: --name NOME, --icon N, --projects DIR, --bin DIR, --with-bin,
rem           --no-zip, --no-source, --out DIR   (dettagli: CUSTOM_BUILD.md)
rem
rem  --with-bin mette il programma nello zip: SOLO se la licenza lo permette.
rem
rem  I percorsi relativi valgono rispetto alla cartella da cui si lancia il BAT.
rem ---------------------------------------------------------------------------
setlocal EnableExtensions
set "HERE=%~dp0"
set "PY=py -3.14"
rem PY_BUILD_PYTHON: interprete alternativo (es. "python" nella GitHub Action)
if defined PY_BUILD_PYTHON set "PY=%PY_BUILD_PYTHON%"
%PY% -c "import sys" >nul 2>&1 || (
    echo [ERRORE] Python 3.14 non trovato ^(serve il launcher "py" di python.org^).
    exit /b 1
)
for /f "delims=" %%A in ('%PY% -c "import struct;print(struct.calcsize('P')*8)"') do set "BITS=%%A"
if not "%BITS%"=="64" (
    echo [ERRORE] Serve Python 3.14 a 64 bit: py-Launch non supporta i 32 bit.
    exit /b 1
)

set "VENV=%HERE%.venv-build"
if not exist "%VENV%\Scripts\python.exe" (
    %PY% -m venv "%VENV%" || exit /b 1
)
"%VENV%\Scripts\python.exe" -m pip install --quiet --upgrade pip
"%VENV%\Scripts\python.exe" -m pip install --quiet -r "%HERE%requirements-build.txt" || exit /b 1

if "%~1"=="" (
    "%VENV%\Scripts\python.exe" "%HERE%tools\custom_build.py" --help
    exit /b 1
)
"%VENV%\Scripts\python.exe" "%HERE%tools\custom_build.py" %*
exit /b %ERRORLEVEL%
