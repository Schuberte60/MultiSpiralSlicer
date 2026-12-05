@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo ================================================
echo MultiSpiralSlicer - Windows-Installation
echo ================================================
echo.

where py >nul 2>nul
if errorlevel 1 (
    echo FEHLER: Python Launcher ^(py^) wurde nicht gefunden.
    echo Bitte Python 3.11 oder neuer installieren und erneut starten.
    goto error
)

if not exist ".venv\Scripts\python.exe" (
    echo Erzeuge virtuelle Umgebung...
    py -3 -m venv .venv
    if errorlevel 1 goto error
) else (
    echo Virtuelle Umgebung bereits vorhanden.
)

rem Entfernt nur Reste eines abgebrochenen pip-Upgrades (~ip*).
rem Das eigentliche pip-Paket wird NICHT waehrend seiner Ausfuehrung aktualisiert.
set "SITEPKG=.venv\Lib\site-packages"
if exist "%SITEPKG%" (
    for /d %%D in ("%SITEPKG%\~ip*") do if exist "%%~fD" (
        echo Entferne unvollstaendigen pip-Rest: %%~nxD
        rmdir /s /q "%%~fD" 2>nul
    )
    for %%F in ("%SITEPKG%\~ip*") do if exist "%%~fF" del /f /q "%%~fF" 2>nul
)

echo.
echo Pruefe vorhandenes pip, ohne pip selbst zu aktualisieren...
.venv\Scripts\python.exe -m pip --version
if errorlevel 1 (
    echo FEHLER: pip in der virtuellen Umgebung ist nicht funktionsfaehig.
    echo Reparaturversuch mit ensurepip...
    .venv\Scripts\python.exe -m ensurepip --upgrade
    if errorlevel 1 goto error
)

echo.
echo Installiere Projektabhaengigkeiten...
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto error

echo.
echo.
echo Pruefe zentrale Python-Module...
.venv\Scripts\python.exe -c "import numpy, scipy, networkx, trimesh, shapely, matplotlib; print('Alle Abhaengigkeiten erfolgreich importiert.')"
if errorlevel 1 (
    echo FEHLER: Mindestens ein Modul fehlt oder ist nicht importierbar.
    echo Installiere die Abhaengigkeiten erneut mit:
    echo .venv\Scripts\python.exe -m pip install --no-cache-dir -r requirements.txt
    goto error
)

echo Installation erfolgreich abgeschlossen.
echo Starten mit run_example.bat
pause
exit /b 0

:error
echo.
echo Installation fehlgeschlagen. Die Fehlermeldung steht oberhalb.
pause
exit /b 1
