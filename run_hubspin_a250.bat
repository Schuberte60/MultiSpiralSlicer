@echo off
setlocal EnableExtensions
cd /d "%~dp0"

rem Hubspin A250 PLA: Innenfuellung, Deckhaut und Brim separat einstellbar.
set "MODEL_FILE=examples\hubspin.stl"
set "OUTPUT_FILE=output\hubspin_a250_pla_205_55.gcode"
set "BRIM_OUTSIDE=6"
set "BRIM_INSIDE=2"
set "BRIM_SPACING=0.45"
set "INFILL_DENSITY=15"
set "INFILL_SPACING=0"
set "TOP_LAYERS=4"
set "TOP_SKIN_SPACING=0.36"
set "BED_TEMPERATURE=55"
set "NOZZLE_TEMPERATURE=205"
set "FAN_PERCENT=100"
set "RETRACT_LENGTH=0.8"
set "Z_HOP=0.0"
rem Hubspin STL-Koordinaten nach A250: X=195.578426, Y=87.772652, Z=-171.079025
set "GCODE_ORIGIN=195.578426 87.772652 -171.079025"

if not exist ".venv\Scripts\python.exe" (
  echo FEHLER: .venv\Scripts\python.exe nicht gefunden. Bitte setup.bat ausfuehren.
  pause
  exit /b 1
)
set "PYTHONPATH=%CD%\src;%PYTHONPATH%"

echo Erzeuge Hubspin-G-Code fuer Snapmaker A250...
echo Brim aussen: %BRIM_OUTSIDE% Linien; innen: %BRIM_INSIDE% Linien; Abstand: %BRIM_SPACING% mm
echo Innenfuellung: %INFILL_DENSITY%%% ; Deckhaut: %TOP_LAYERS% Schichten
if "%INFILL_SPACING%"=="0" (
  .venv\Scripts\python.exe -m multispiral_slicer "%MODEL_FILE%" --layered-print --walls 3 --line-width 0.4 --layer-height 0.2 --first-layer-height 0.2 --bottom-thickness 0 --brim-outside %BRIM_OUTSIDE% --brim-inside %BRIM_INSIDE% --brim-spacing %BRIM_SPACING% --infill-density %INFILL_DENSITY% --top-layers %TOP_LAYERS% --top-skin-spacing %TOP_SKIN_SPACING% --gcode-output "%OUTPUT_FILE%" --bed-temperature %BED_TEMPERATURE% --nozzle-temperature %NOZZLE_TEMPERATURE% --fan-percent %FAN_PERCENT% --retract-length %RETRACT_LENGTH% --z-hop %Z_HOP% --gcode-origin %GCODE_ORIGIN%
) else (
  .venv\Scripts\python.exe -m multispiral_slicer "%MODEL_FILE%" --layered-print --walls 3 --line-width 0.4 --layer-height 0.2 --first-layer-height 0.2 --bottom-thickness 0 --brim-outside %BRIM_OUTSIDE% --brim-inside %BRIM_INSIDE% --brim-spacing %BRIM_SPACING% --infill-density %INFILL_DENSITY% --infill-spacing %INFILL_SPACING% --top-layers %TOP_LAYERS% --top-skin-spacing %TOP_SKIN_SPACING% --gcode-output "%OUTPUT_FILE%" --bed-temperature %BED_TEMPERATURE% --nozzle-temperature %NOZZLE_TEMPERATURE% --fan-percent %FAN_PERCENT% --retract-length %RETRACT_LENGTH% --z-hop %Z_HOP% --gcode-origin %GCODE_ORIGIN%
)
if errorlevel 1 (
  echo FEHLER: G-Code-Erzeugung fehlgeschlagen. Es wurde kein Druckauftrag freigegeben.
  pause
  exit /b 1
)
echo.
echo FERTIG: %OUTPUT_FILE%
echo Pruefbericht: output\hubspin_a250_pla_205_55.report.txt
pause
