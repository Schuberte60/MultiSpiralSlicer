@echo off
setlocal EnableExtensions

rem Bodendicke in mm: 0 = kein Boden; maximal 2x Bahnbreite (bei 0.40 mm: 0.80 mm)
rem Testmodell: schale_zackrand.stl oder hubspin.stl
set "MODEL_FILE=examples\schale_zackrand.stl"
set "BOTTOM_THICKNESS=0.0"
set "LAYER_HEIGHT=0.2"
set "NOZZLE_DIAMETER=0.4"
set "BOTTOM_FILL_SPACING=0.36"
set "FILAMENT_DIAMETER=1.75"
set "FLOW_MULTIPLIER=1.0"
set "EXPORT_GCODE=1"
set "BED_TEMPERATURE=55"
set "NOZZLE_TEMPERATURE=205"
set "FAN_PERCENT=100"
set "RETRACT_LENGTH=0.8"
set "Z_HOP=0.0"
rem STL-Modelle sind hier um XY=0 zentriert; Offset zum A250-Ursprung (links/vorne)
set "GCODE_ORIGIN=115 125 0"
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo FEHLER: Virtuelle Umgebung fehlt. Bitte zuerst setup.bat ausfuehren.
  pause
  exit /b 1
)

rem Das Projekt verwendet ein src/-Layout. Python muss dieses Verzeichnis
rem explizit in seinem Modulsuchpfad kennen.
set "PYTHONPATH=%CD%\src;%PYTHONPATH%"

echo Pruefe Paketimport...
.venv\Scripts\python.exe -c "import multispiral_slicer; print('MultiSpiralSlicer', multispiral_slicer.__version__)"
if errorlevel 1 (
  echo FEHLER: Paket multispiral_slicer konnte nicht geladen werden.
  echo Erwarteter Paketpfad: %CD%\src\multispiral_slicer
  pause
  exit /b 1
)

echo Erzeuge vollstaendigen schichtweisen A250-Druckauftrag...
if "%EXPORT_GCODE%"=="1" (
  .venv\Scripts\python.exe -m multispiral_slicer "%MODEL_FILE%" --layered-print --walls 3 --line-width 0.4 --bottom-thickness %BOTTOM_THICKNESS% --layer-height %LAYER_HEIGHT% --first-layer-height 0.2 --filament-diameter %FILAMENT_DIAMETER% --flow-multiplier %FLOW_MULTIPLIER% --bottom-fill-spacing %BOTTOM_FILL_SPACING% --gcode-output output\a250_layered_print.gcode --retract-length %RETRACT_LENGTH% --z-hop %Z_HOP% --gcode-origin %GCODE_ORIGIN% --bed-temperature %BED_TEMPERATURE% --nozzle-temperature %NOZZLE_TEMPERATURE% --fan-percent %FAN_PERCENT%
) else (
  .venv\Scripts\python.exe -m multispiral_slicer "%MODEL_FILE%" --spiral-preview --walls 3 --line-width 0.4 --bottom-thickness %BOTTOM_THICKNESS% --layer-height %LAYER_HEIGHT% --output output\spiral_preview.png
)
if errorlevel 1 (
  echo Spiralvorschau konnte nicht erstellt werden.
  pause
  exit /b 1
)

echo Modell: %MODEL_FILE%
echo Ergebnis: output\a250_layered_print.gcode und output\a250_layered_print.report.txt
if "%EXPORT_GCODE%"=="1" echo Vollstaendiger schichtweiser Wand-G-Code: output\a250_layered_print.gcode
pause
