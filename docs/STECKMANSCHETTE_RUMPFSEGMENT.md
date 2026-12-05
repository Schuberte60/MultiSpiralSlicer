# Steckmanschette für r-seg1.stl

## Geometrie

Die Quell-STL erstreckt sich von Z=60 bis Z=120 mm. Das Werkzeug verschiebt das gesamte Modell um 60 mm nach unten: Unterkante Z=0 mm. Die Manschette wird an der größten geschlossenen Kontur nahe dem oberen Ende angesetzt und steht 5 mm über. Die beiden kleineren getrennten Konturen werden nicht zur Manschette erweitert.

Standardwerte:

| Parameter | Wert |
|---|---:|
| Manschettenhöhe | 5,0 mm |
| Radiales Steckspiel je Seite | 0,5 mm |
| Manschettenwandstärke | 1,2 mm |
| Einzug der äußeren Manschettenkontur gegenüber der Hauptkontur | 1,7 mm |
| Z-Unterkante | 0 mm |
| Z-Oberkante | 65 mm |

Die 1,2 mm Wandstärke ist ein Startwert aus drei 0,4-mm-Wandbahnen. Sie ist unabhängig von der Anzahl der Slicer-Wandbahnen einstellbar. Das Spiel von 0,5 mm ist radial je Seite, also 1,0 mm im Durchmesser.

## Erzeugung unter Windows

Aus der Projektwurzel `MultiSpiralSlicer`:

```powershell
$env:PYTHONPATH = "$PWD\src"
.\.venv\Scripts\python.exe .\tools\create_segment_sleeve.py .\examples\r-seg1.stl `
  --output .\output\r-seg1_mit_manschette.stl `
  --sleeve-height 5.0 `
  --clearance 0.5 `
  --wall-thickness 1.2
```

Das Ergebnis `output/r-seg1_mit_manschette.stl` anschließend in Luban bzw. MultiSpiralSlicer laden. Für ein anderes Passungsspiel z.B. `--clearance 0.35`; für andere Wandstärke z.B. `--wall-thickness 1.6`.

## Wichtige Einschränkung

Das Original-STL ist kein wasserdichtes Gesamtmesh und besteht aus 59 getrennten Komponenten. Das Werkzeug verändert diese Komponenten nicht außer der Z-Verschiebung und führt keine automatische Reparatur durch. Die Manschette selbst wird als geschlossener Ring erzeugt und separat auf Wasserdichtheit geprüft. Die Gesamtausgabe bleibt wegen der offenen/nicht verbundenen Quellkomponenten nicht wasserdicht. Daher vor dem Druck die Schnittansicht und Wandkontinuität in Luban kontrollieren.
