@echo off
REM RUN.bat — the one-line door for Windows NATIVE (no WSL2).
REM
REM   RUN.bat
REM
REM The read-restore kit's contract, verbatim: plain python3, no deployment,
REM no network, runs anywhere python 3.8+ lives. Receipts are files, not just
REM stdout. Removal is deleting this directory. A different digest means a
REM different pin, a different cycle count, or a real finding — check them
REM in that order.
REM
REM The kit's python is pure stdlib (no fcntl, no posix-only imports) — the
REM same bytes run on Windows native, WSL2, Linux, and the seats. The backend
REM detection (fcntl vs msvcrt) is the read-restore battery's pattern; the
REM lean instrument needs no backend-specific code.
setlocal
cd /d "%~dp0"
for /f "tokens=*" %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-ddTHH:mm:ssZ"') do set TS=%%i
echo [hybrid-door] %TS% - the dual-purpose hybrid instrument (Windows native)
echo.

echo --- 1. instrument tests ---
python test_kernel_latch.py 2>&1 | findstr /C:"ALL 5"
python test_kernel_unify.py 2>&1 | findstr /C:"ALL 5"
python test_hybrid.py 2>&1 | findstr /C:"ALL 5"
echo.

echo --- 2. the LEAN instrument run (real data from real runs, 3oltan-seo's shape) ---
python lean_arm.py 2>&1 | findstr /C:"gate letter" /C:"per-run" /C:"falsifier" /C:"discriminator" /C:"saved"
echo.

echo --- 3. receipts ---
if exist results\lean_verdict.json (
    for /f "tokens=*" %%i in ('powershell -NoProfile -Command "(Get-FileHash results\lean_verdict.json -Algorithm SHA256).Hash.Substring(0,16)"') do echo results\lean_verdict.json: %%i
) else (
    echo results\lean_verdict.json: MISSING
)
echo.
echo [hybrid-door] done %TS% - receipts in results\, removal is deleting this directory
endlocal
