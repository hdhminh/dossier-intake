@echo off
setlocal enabledelayedexpansion

echo(===============================
echo( Building DossierFlowAutomation.exe (RELEASE PIPELINE) ...
echo(===============================

rem Leave empty by default for share-safe repository.
set "SIGN_THUMBPRINT="
rem or use PFX:
rem set "SIGN_PFX=C:\path\to\codesign.pfx"
rem set "SIGN_PFX_PASS=YourPassword"


rem --- Paths
set "ROOT=%~dp0"
set "VENV=%ROOT%.venv"
set "PY=%VENV%\Scripts\python.exe"

if not exist "%PY%" (
  echo( ERROR: Python was not found in venv: %PY%
  echo( Activate or recreate `.venv` and run again.
  pause & exit /b 1
)

rem --- Cleanup
if exist dist rmdir /s /q dist
if exist build rmdir /s /q build
if exist out rmdir /s /q out
del /q *.spec 2>nul

rem --- Tools
echo( Installing build dependencies...
call "%PY%" -m pip install -U pip >nul
call "%PY%" -m pip install -r requirements.txt >nul
call "%PY%" -m pip install "pyinstaller==6.17.0" cryptography >nul

rem --- Step 1: test
echo( [1/4] Running unit tests...
call "%PY%" -m unittest discover -s tests -p "test_*.py" -v
if errorlevel 1 (
  echo( ERROR: Unit tests failed.
  pause & exit /b 1
)

rem --- Step 2: make/sign manifest
echo( [2/4] Building integrity manifest + signature...
if not exist tools mkdir tools
if not exist tools\make_manifest.py (
  echo( ERROR: tools\make_manifest.py not found. Please add the file.
  pause & exit /b 1
)
if not exist keys\integrity_private.pem (
  echo( ERROR: Missing keys\integrity_private.pem
  echo( Generate local integrity keys first. See keys\README.md
  pause & exit /b 1
)
call "%PY%" tools\make_manifest.py app >nul
if errorlevel 1 (
  echo( ERROR: Manifest generation failed.
  pause & exit /b 1
)
call "%PY%" tools\sign_manifest.py --manifest integrity_manifest.json --private-key keys\integrity_private.pem --signature integrity_manifest.json.sig >nul
if errorlevel 1 (
  echo( ERROR: Manifest signing failed.
  pause & exit /b 1
)
call "%PY%" tools\verify_manifest_signature.py --manifest integrity_manifest.json --signature integrity_manifest.json.sig --public-key keys\integrity_public.pem >nul
if errorlevel 1 (
  echo( ERROR: Manifest signature verify failed.
  pause & exit /b 1
)

rem --- Optional version file
set "VER_ARG="
if exist "%ROOT%version_info.txt" set "VER_ARG=--version-file version_info.txt"

rem --- Step 3: package
echo( [3/4] PyInstaller packaging...
call "%PY%" -m PyInstaller --clean --noconfirm --onefile --windowed --noupx ^
 --name DossierFlowAutomation ^
 %VER_ARG% ^
 --collect-submodules playwright ^
 --collect-data playwright ^
 --collect-binaries playwright ^
 --add-data "integrity_manifest.json;data" ^
 --add-data "integrity_manifest.json.sig;data" ^
 --add-data "keys\integrity_public.pem;data" ^
 --add-data "%VENV%\Lib\site-packages\playwright\driver\package;playwright\\driver\\package" ^
 __main__.py

if errorlevel 1 (
  echo( ERROR: PyInstaller build failed.
  pause & exit /b 1
)

echo(
echo(===============================
echo( Build OK: dist\DossierFlowAutomation.exe
echo(===============================

rem =======================
rem Step 4: sign executable (robust)
rem =======================
echo( [4/4] Signing executable...
if defined SIGN_SKIP (
  echo( [Sign] Skip signing (SIGN_SKIP=1)
  goto :end_all
)

set "EXE=dist\DossierFlowAutomation.exe"
if not exist "%EXE%" (
  echo( [Sign] ERROR: %EXE% not found.
  exit /b 1
)

rem Ensure signtool is available
where signtool >nul 2>nul
if errorlevel 1 (
  for %%S in (
    "C:\Program Files (x86)\Windows Kits\10\bin\10.0.22621.0\x64"
    "C:\Program Files (x86)\Windows Kits\10\bin\10.0.22000.0\x64"
    "C:\Program Files (x86)\Windows Kits\10\bin\x64"
  ) do (
    if exist "%%~S\signtool.exe" set "PATH=%%~S;%PATH%"
  )
)
where signtool >nul 2>nul || (
  echo( [Sign] ERROR: signtool.exe not found. Install Windows SDK or add to PATH.
  exit /b 1
)

set "TSA1=http://timestamp.digicert.com"
set "TSA2=http://timestamp.sectigo.com"
set "TSA3=http://rfc3161timestamp.globalsign.com/advanced"
set "TSA_LEG=http://timestamp.sectigo.com"  rem used with /t (legacy)

set "SIGNED=0"

rem --- Mode A: Store thumbprint
if defined SIGN_THUMBPRINT (
  set "TP=%SIGN_THUMBPRINT%"
  rem clean spaces & zero-width chars
  set "TP=%TP: =%"
  for /f "usebackq tokens=*" %%Z in (`powershell -noprofile -command "$t='%TP%';$t -replace '\\u200E|\\u200F',''"`) do set "TP=%%Z"

  echo( [Sign] Store signing with thumbprint: %TP%
  for %%T in ("%TSA1%" "%TSA2%" "%TSA3%") do (
    echo( [Sign]  -> CU\My  TSA=%%~T
    signtool sign /v /fd SHA256 /tr %%~T /td SHA256 /sha1 %TP% "%EXE%"
    if not errorlevel 1 ( set "SIGNED=1" & goto :VERIFY )

    echo( [Sign]  -> LM\My  TSA=%%~T
    signtool sign /v /fd SHA256 /tr %%~T /td SHA256 /sm /sha1 %TP% "%EXE%"
    if not errorlevel 1 ( set "SIGNED=1" & goto :VERIFY )
  )

  if "%SIGNED%"=="0" (
    echo( [Sign]  -> fallback legacy /t (CU\My)
    signtool sign /v /fd SHA256 /t %TSA_LEG% /sha1 %TP% "%EXE%" && (set "SIGNED=1" & goto :VERIFY)
    echo( [Sign]  -> fallback legacy /t (LM\My)
    signtool sign /v /fd SHA256 /t %TSA_LEG% /sm /sha1 %TP% "%EXE%" && (set "SIGNED=1" & goto :VERIFY)
  )
)

rem --- Mode B: PFX
if "%SIGNED%"=="0" if defined SIGN_PFX if exist "%SIGN_PFX%" (
  echo( [Sign] PFX signing: %SIGN_PFX%
  for %%T in ("%TSA1%" "%TSA2%" "%TSA3%") do (
    echo( [Sign]  -> TSA=%%~T
    if defined SIGN_PFX_PASS (
      signtool sign /v /fd SHA256 /tr %%~T /td SHA256 /f "%SIGN_PFX%" /p "%SIGN_PFX_PASS%" "%EXE%"
    ) else (
      signtool sign /v /fd SHA256 /tr %%~T /td SHA256 /f "%SIGN_PFX%" "%EXE%"
    )
    if not errorlevel 1 ( set "SIGNED=1" & goto :VERIFY )
  )

  if "%SIGNED%"=="0" (
    echo( [Sign]  -> fallback legacy /t
    if defined SIGN_PFX_PASS (
      signtool sign /v /fd SHA256 /t %TSA_LEG% /f "%SIGN_PFX%" /p "%SIGN_PFX_PASS%" "%EXE%"
    ) else (
      signtool sign /v /fd SHA256 /t %TSA_LEG% /f "%SIGN_PFX%" "%EXE%"
    )
    if not errorlevel 1 ( set "SIGNED=1" & goto :VERIFY )
  )
)

if "%SIGNED%"=="0" (
  echo( [Sign] ERROR: Signing failed (no valid cert or TSA blocked).
  exit /b 1
)

:VERIFY
echo( [Sign] Verify signature...
signtool verify /pa /v /tw "%EXE%" || (
  echo( [Sign] ERROR: Verify failed.
  exit /b 1
)
echo( [Sign] Signed OK.


:end_all
echo(
echo( All done.
echo( Requirement: Build machine should have Google Chrome Stable installed.
pause
endlocal

