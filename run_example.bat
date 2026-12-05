@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Bitte zuerst setup.bat ausfuehren.
  pause
  exit /b 1
)
set "PYTHONPATH=%CD%\src"
echo Pruefe Python-Abhaengigkeiten...
.venv\Scripts\python.exe -c "import numpy, scipy, networkx, trimesh, shapely, matplotlib" >nul 2>nul
if errorlevel 1 (
  echo FEHLER: Python-Abhaengigkeiten fehlen. Bitte setup.bat starten.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -m multispiral_slicer examples\schale_zackrand.stl --z 10 25 40 --walls 3 --line-width 0.4 --output output\schale_preview.png
if errorlevel 1 pause
