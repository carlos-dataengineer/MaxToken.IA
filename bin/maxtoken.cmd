@echo off
rem maxtoken para Windows (cmd e PowerShell). A logica fica em scripts\launcher.py.
rem Uso: maxtoken [argumentos do claude...] ^| dashboard ^| doctor ^| update ^| report ^| version
rem Variavel: MT_PYTHON forca o interpretador (caminho completo do python.exe).
setlocal
set "MT_ROOT=%~dp0.."
set "MT_PY="
if defined MT_PYTHON (
  set "MT_PY="%MT_PYTHON%""
  goto run
)
for %%C in ("py -3" "python" "python3") do (
  call :probe %%~C && goto run
)
echo maxtoken: Python 3.10+ nao encontrado. Instale em https://www.python.org/downloads/ e marque "Add python.exe to PATH". 1>&2
exit /b 1
:probe
%* -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1 || exit /b 1
set "MT_PY=%*"
exit /b 0
:run
%MT_PY% -I -X utf8 "%MT_ROOT%\scripts\launcher.py" %*
exit /b %ERRORLEVEL%
