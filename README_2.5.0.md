# MultiSpiralSlicer 2.5.0 – Hubspin / Snapmaker A250

## Hubspin-G-Code unter Windows erzeugen

1. Projektordner `MultiSpiralSlicer` öffnen.
2. Falls nötig einmal `setup.bat` ausführen.
3. `run_hubspin_a250.bat` doppelklicken.
4. Ergebnis: `output\hubspin_a250_pla_205_55.gcode` und zugehöriger Prüfbericht.

## Brim-Einstellungen

Am Anfang von `run_hubspin_a250.bat`:

```bat
set "BRIM_OUTSIDE=6"
set "BRIM_INSIDE=2"
set "BRIM_SPACING=0.45"
```

- `BRIM_OUTSIDE`: zusätzliche geschlossene Schleifen ausserhalb der Materialkontur.
- `BRIM_INSIDE`: zusätzliche geschlossene Schleifen innerhalb der Materialkontur.
- `BRIM_SPACING`: Abstand der Schleifen in mm.
- `0` schaltet die jeweilige Seite aus.

Direkt über die Kommandozeile stehen dieselben Optionen zur Verfügung:

```powershell
.\.venv\Scripts\python.exe -m multispiral_slicer .\examples\hubspin.stl `
  --layered-print --walls 3 --line-width 0.4 `
  --layer-height 0.2 --first-layer-height 0.2 --bottom-thickness 0 `
  --brim-outside 6 --brim-inside 2 --brim-spacing 0.45 `
  --gcode-output .\output\hubspin_a250_pla_205_55.gcode `
  --bed-temperature 55 --nozzle-temperature 205 --fan-percent 100 `
  --retract-length 0.8 --z-hop 0 `
  --gcode-origin 195.578426 87.772652 -171.079025
```

## Hinweis zum Mesh

`hubspin.stl` ist nicht wasserdicht. Version 2.5.0 prüft deshalb jede erzeugte Schichtebene auf geschlossene Schnittkonturen und bricht bei offenen/fehlenden Konturen ab. Das ist keine automatische Reparatur des STL. Der G-Code enthält Wände und Brim, aber keine Innenfüllung und keine Deckhaut. Vor dem realen Druck in Luban prüfen und den Druck beaufsichtigen.
