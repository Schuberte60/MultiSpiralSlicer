@echo off
setlocal EnableExtensions
rem ================================================================
rem MultiSpiralSlicer - Multi-Vase (mehrwandiger Vasenmodus), Snapmaker A250
rem Aussenwand = durchgehende Helix ohne Z-Naht, Innenwaende verschachtelt.
rem ================================================================
set "MODEL_FILE=examples\r-seg1a.stl"
set "WALLS=3"
set "LINE_WIDTH=0.4"
set "LAYER_HEIGHT=0.2"
set "FIRST_LAYER_HEIGHT=0.2"
set "BOTTOM_LAYERS=0"
set "PRINT_SPEED=30"
set "FIRST_LAYER_SPEED=20"
set "NOZZLE_TEMPERATURE=205"
set "BED_TEMPERATURE=55"
set "FAN_PERCENT=100"
set "RETRACT_LENGTH=0.8"
rem Konturreparatur: Naehte bis GAP_TOLERANCE mm schliessen; Oeffnungen bis BRIDGE_OPENINGS mm zudrucken (0 = aus)
set "GAP_TOLERANCE=0.3"
set "BRIDGE_OPENINGS=15"
rem Einwaerts-Stufen (z.B. Lufteinlass) als Rampe mit max. Winkel in Grad drucken (0 = aus, typisch 45)
set "MAX_OVERHANG_ANGLE=45"
rem Hoehenbaender ohne geschlossene Aussenwand bis FILL_MISSING_LAYERS mm aus den Nachbarschichten interpolieren (0 = aus)
set "FILL_MISSING_LAYERS=10"
rem Steck-/Klebemanschette: none = keine, top = oben, bottom = unten (Segment wird angehoben)
set "SLEEVE=none"
set "SLEEVE_HEIGHT=5.0"
set "SLEEVE_CLEARANCE=0.5"
rem Ohne GCODE_ORIGIN wird das Modell automatisch mittig auf das Bett gelegt (Z-min = 0).
set "GCODE_ORIGIN="

cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo FEHLER: Virtuelle Umgebung fehlt. Bitte zuerst setup.bat ausfuehren.
  pause
  exit /b 1
)
set "PYTHONPATH=%CD%\src;%PYTHONPATH%"
for %%F in ("%MODEL_FILE%") do set "MODEL_NAME=%%~nF"
set "ORIGIN_ARG="
if not "%GCODE_ORIGIN%"=="" set "ORIGIN_ARG=--gcode-origin %GCODE_ORIGIN%"

.venv\Scripts\python.exe -m multispiral_slicer "%MODEL_FILE%" --multi-vase --walls %WALLS% --line-width %LINE_WIDTH% --layer-height %LAYER_HEIGHT% --first-layer-height %FIRST_LAYER_HEIGHT% --bottom-layers %BOTTOM_LAYERS% --print-speed %PRINT_SPEED% --first-layer-speed %FIRST_LAYER_SPEED% --nozzle-temperature %NOZZLE_TEMPERATURE% --bed-temperature %BED_TEMPERATURE% --fan-percent %FAN_PERCENT% --retract-length %RETRACT_LENGTH% --gap-tolerance %GAP_TOLERANCE% --bridge-openings %BRIDGE_OPENINGS% --max-overhang-angle %MAX_OVERHANG_ANGLE% --fill-missing-layers %FILL_MISSING_LAYERS% --sleeve %SLEEVE% --sleeve-height %SLEEVE_HEIGHT% --sleeve-clearance %SLEEVE_CLEARANCE% --gcode-output "output\%MODEL_NAME%_multivase.gcode" %ORIGIN_ARG%
if errorlevel 1 (
  echo FEHLER bei der G-Code-Erzeugung.
  pause
  exit /b 1
)
echo.
echo Fertig. G-Code, Bericht und Vorschau liegen im Ordner output.
pause
