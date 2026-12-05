# MultiSpiralSlicer 2.8.0

## Parametrische Steckmanschette und Z=0-Ausrichtung

- Die Steckmanschette kann beim G-Code-Slicen direkt mit `--sleeve-print` aktiviert werden.
- Einstellbar: `--sleeve-height` (5.0 mm), `--sleeve-wall-thickness` (1.2 mm), `--sleeve-clearance` (0.5 mm radial je Seite) und `--sleeve-sample-depth` (0.1 mm).
- Es wird nur die größte geschlossene Kontur am oberen Ende als Manschettenbasis verwendet; kleinere Konturen bleiben unverändert.
- Die Eingabe-STL wird nicht verändert. Die Manschette wird nur für die G-Code-Erzeugung zum Mesh hinzugefügt.
- Standardmäßig wird das gesamte Modell automatisch so verschoben, dass Z-min = 0 mm. Mit `--keep-original-z` lässt sich die ursprüngliche Z-Lage beibehalten.
- Alle bisherigen Wand-, Boden-, Infill-, Deckhaut-, Brim- und A250-G-Code-Funktionen bleiben erhalten.

## Beispiel

```powershell
$env:PYTHONPATH = "$PWD\src"
.\.venv\Scripts\python.exe -m multispiral_slicer .\examples\r-seg1.stl `
  --layered-print --sleeve-print `
  --sleeve-height 5.0 --sleeve-wall-thickness 1.2 --sleeve-clearance 0.5 `
  --walls 3 --line-width 0.4 --layer-height 0.2 --first-layer-height 0.2 `
  --bottom-thickness 0 --infill-density 0 --top-layers 0 `
  --gcode-output .\output\r-seg1_a250.gcode
```

Ohne `--sleeve-print` wird keine Manschette ergänzt. Z-min wird trotzdem standardmäßig auf 0 gesetzt.
