# MultiSpiralSlicer 2.4.0 – Snapmaker A250

## A250-Druckauftrag erzeugen (Windows)
1. Projektordner `MultiSpiralSlicer` öffnen.
2. Vorhandene `.venv` unverändert belassen.
3. `run_spiral_preview.bat` starten.
4. G-Code: `output\a250_layered_print.gcode`; Prüfbericht: `output\a250_layered_print.report.txt`.

Standardwerte: PLA 205 °C Düse, 55 °C Bett, 100 % Lüfter, 0.4 mm Linienbreite, 0.2 mm Schichthöhe, drei Wände, 0 mm Bodendicke. Bodendicke bleibt von 0 bis maximal zweimal Linienbreite einstellbar.

Alternativ per Kommandozeile:

```powershell
$env:PYTHONPATH="$PWD\src"
python -m multispiral_slicer examples/schale_zackrand.stl --layered-print --walls 3 --line-width 0.4 --layer-height 0.2 --first-layer-height 0.2 --bottom-thickness 0 --gcode-output output/a250_layered_print.gcode --gcode-origin 115 125 0 --bed-temperature 55 --nozzle-temperature 205 --fan-percent 100
```

## Wichtige Einschränkung
Der Layer-Modus druckt die aus der STL abgeleiteten Wandkonturen und optional den Boden. Innenfüllung und Deckhaut sind noch nicht implementiert. Die Standard-Start-/Endsequenz verwendet verbreitete Marlin-Befehle; sie ist keine bestätigte Firmware-Simulation des konkreten Geräts. Vor dem realen Druck G-Code in Luban/Preview prüfen und den ersten Lauf beaufsichtigen.
