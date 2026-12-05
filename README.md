# MultiSpiralSlicer
Slicer für den Vasenmodus mit mehreren Wänden – Python, Zieldrucker Snapmaker A250.

**Neu in 2.9.0:** mehrwandiger Vasenmodus `--multi-vase` (Außenwand als nahtlose Helix, Innenwände verschachtelt) inklusive Konturreparatur für nicht wasserdichte STL-Modelle. Details: [README_2.9.0.md](README_2.9.0.md), Schnellstart: `run_multivase.bat`.

**Anleitung zum Lesen im Browser:** [ANLEITUNG.html](ANLEITUNG.html) (Doppelklick, bebildert).

Tests: `PYTHONPATH=src python -m unittest discover -s tests`

---

# MultiSpiralSlicer 2.8.0 – Benutzerhandbuch

## 1. Zweck und Druckstrategie

MultiSpiralSlicer erzeugt aus einem STL-Modell konventionelle, schichtweise FDM-Werkzeugwege und einen Marlin-kompatiblen G-Code-Druckauftrag für das konfigurierte Snapmaker-A250-Profil. Die Spiralvorschau bleibt zusätzlich erhalten. Der schichtweise Druck umfasst jetzt:

- Außen- und Innenwände (Anzahl mit `--walls`),
- optionalen massiven Boden (`--bottom-thickness`),
- optionale zusätzliche Brim-Schleifen innen und außen,
- sparse Innenfüllung mit einstellbarer Dichte,
- vollständig gefüllte Deckhaut über die gewählte Anzahl oberster Schichten,
- Startsequenz mit Homing und Heizbett-/Düsenaufheizung, Retraktion bei Leerfahrten, Lüftersteuerung und Endsequenz.

Die Innenfüllung wird auf die vom Wandaufbau verbleibende Kernfläche begrenzt. Sie wird nicht über die Wandbahnen gelegt. Die Deckhaut ersetzt in den obersten Schichten die sparse Innenfüllung durch eng gesetzte, abwechselnd ausgerichtete Vollfülllinien.

## 2. Installation unter Windows

1. ZIP vollständig entpacken; der Projektordner muss `MultiSpiralSlicer` heißen.
2. Eine vorhandene `.venv` im Projektordner bleibt unverändert. Falls noch keine virtuelle Umgebung eingerichtet ist, einmal `setup.bat` ausführen.
3. STL-Datei in `examples` ablegen oder den Pfad zur STL-Datei beim Aufruf angeben.
4. G-Code aus der Projektwurzel erzeugen, damit relative Dateipfade stimmen.

## 3. Schnellstart: Hubspin auf dem Snapmaker A250

Die Datei `run_hubspin_a250.bat` ist ein vorkonfiguriertes Beispiel. Einstellungen am Anfang der Batchdatei:

```bat
set "INFILL_DENSITY=15"
set "INFILL_SPACING=0"
set "TOP_LAYERS=4"
set "TOP_SKIN_SPACING=0.36"
set "BRIM_OUTSIDE=6"
set "BRIM_INSIDE=2"
set "BRIM_SPACING=0.45"
```

`INFILL_SPACING=0` bedeutet: Linienabstand automatisch aus der Dichte berechnen. Ein Wert größer 0 erzwingt einen festen Abstand in mm. Anschließend `run_hubspin_a250.bat` doppelklicken. Ergebnis und Prüfbericht werden im Ordner `output` abgelegt.

## 4. Aufrufbeispiel in PowerShell

Aus der Projektwurzel `MultiSpiralSlicer`:

```powershell
$env:PYTHONPATH = "$PWD\src"
.\.venv\Scripts\python.exe -m multispiral_slicer .\examples\hubspin.stl `
  --layered-print `
  --walls 3 `
  --line-width 0.4 `
  --layer-height 0.2 `
  --first-layer-height 0.2 `
  --bottom-thickness 0 `
  --infill-density 15 `
  --top-layers 4 `
  --top-skin-spacing 0.36 `
  --brim-outside 6 `
  --brim-inside 2 `
  --brim-spacing 0.45 `
  --gcode-output .\output\hubspin_a250_pla_205_55.gcode `
  --bed-temperature 55 `
  --nozzle-temperature 205 `
  --fan-percent 100 `
  --retract-length 0.8 `
  --z-hop 0 `
  --gcode-origin 195.578426 87.772652 -171.079025
```

Alternativ in einer einzigen Zeile (z.B. für eine andere Shell):

```text
python -m multispiral_slicer examples/hubspin.stl --layered-print --walls 3 --line-width 0.4 --layer-height 0.2 --first-layer-height 0.2 --bottom-thickness 0 --infill-density 15 --top-layers 4 --top-skin-spacing 0.36 --brim-outside 6 --brim-inside 2 --brim-spacing 0.45 --gcode-output output/hubspin_a250.gcode --bed-temperature 55 --nozzle-temperature 205 --fan-percent 100 --retract-length 0.8 --z-hop 0 --gcode-origin 195.578426 87.772652 -171.079025
```

## 5. Parameterreferenz

| Parameter | Bedeutung | Standard | Hinweise |
|---|---|---:|---|
| `--layered-print` | Schichtweisen Druck aktivieren | aus | Für G-Code-Erzeugung erforderlich. |
| `--walls N` | Anzahl Wandbahnen | 3 | 1 bis 10. |
| `--line-width MM` | Extrusionsbahnbreite | 0.4 | In mm; muss zur Düse passen. |
| `--layer-height MM` | reguläre Schichthöhe | 0.2 | In mm. |
| `--first-layer-height MM` | erste Schichthöhe | 0.2 | Darf nicht größer als `--layer-height` sein. |
| `--bottom-thickness MM` | massive Bodendicke | 0 | 0 = kein Boden; maximal 2 × Linienbreite. |
| `--infill-density PCT` | sparse Innenfüllung | 15 | 0 bis 100 %. 0 schaltet nur die sparse Füllung aus; Deckhaut bleibt möglich. |
| `--infill-spacing MM` | fixer Abstand der Infill-Linien | automatisch | Wenn nicht gesetzt, wird der Abstand aus der Dichte abgeleitet: ungefähr Linienbreite / Dichte. Mindestens 0,5 × Linienbreite. |
| `--top-layers N` | Anzahl massiver Deckhaut-Schichten | 4 | 0 bis 100; 0 deaktiviert die Deckhaut. |
| `--top-skin-spacing MM` | Linienabstand der Deckhaut | 0,9 × Linienbreite | Engere Abstände ergeben eine geschlossenere Oberfläche, erhöhen aber Materialverbrauch. |
| `--brim-outside N` | Brim-Schleifen außerhalb | 0 | 0 bis 50. |
| `--brim-inside N` | Brim-Schleifen innerhalb | 0 | 0 bis 50. |
| `--brim-spacing MM` | Abstand der Brim-Schleifen | Linienbreite | Mindestens 0,5 × Linienbreite. |
| `--bed-temperature C` | Heizbett-Solltemperatur | 55 | Profil-/Materialabhängig. |
| `--nozzle-temperature C` | Düsen-Solltemperatur | 205 | Profil-/Materialabhängig. |
| `--fan-percent PCT` | Bauteillüfter | 100 | 0 bis 100 %. |
| `--retract-length MM` | Retraktion bei Leerfahrt | 0.8 | In mm. |
| `--z-hop MM` | Z-Anhebung bei Leerfahrt | 0 | In mm; muss in den Bauraum passen. |
| `--gcode-origin X Y Z` | Offset der STL-Koordinaten | 0 0 0 | Muss zur realen Position auf dem Druckbett passen. |
| `--gcode-output DATEI` | Ziel-G-Code | – | Für `--layered-print` erforderlich. |

### Dichte und Linienabstand

Die Dichte steuert den Abstand der sparsamen Innenfülllinien. Bei 0,4 mm Linienbreite ergeben 15 % etwa 2,67 mm Linienabstand. Höhere Dichte bedeutet enger stehende Linien und mehr Material. Bei 100 % sparse density ist die Füllung nahezu vollflächig; für die obersten Schichten wird unabhängig davon die definierte Deckhaut verwendet. Ein expliziter `--infill-spacing`-Wert hat Vorrang vor der automatischen Berechnung.

### Deckhaut

`--top-layers 4` bei 0,2 mm Schichthöhe erzeugt eine Deckhaut von nominal 0,8 mm. Die Deckhaut wird innerhalb der Wandhülle gefüllt. Der Linienabstand wird über `--top-skin-spacing` festgelegt; die Richtung wechselt zwischen den Schichten um 90 Grad.

### Steckmanschette und automatische Z-Nullung (Version 2.8.0)

Für Rumpfsegmente kann die innere Steckmanschette direkt beim G-Code-Slicen zugeschaltet werden. Die Eingabe-STL wird dabei nicht verändert:

| Parameter | Standard | Bedeutung |
|---|---:|---|
| `--sleeve-print` | aus | Steckmanschette erzeugen |
| `--sleeve-height` | 5.0 mm | Höhe oberhalb der vorhandenen oberen Kontur |
| `--sleeve-wall-thickness` | 1.2 mm | Wandstärke der Manschette |
| `--sleeve-clearance` | 0.5 mm | radiales Spiel je Seite |
| `--sleeve-sample-depth` | 0.1 mm | Konturabtastung unterhalb des oberen Randes |
| `--keep-original-z` | aus | Ursprüngliche Z-Lage beibehalten; sonst wird Z-min automatisch auf 0 gesetzt |

Die Manschette folgt der größten geschlossenen Kontur am oberen Ende. Kleinere getrennte Konturen werden nicht als Manschettenbasis verwendet.

Beispiel für `r-seg1.stl`:

```powershell
$env:PYTHONPATH = "$PWD\src"
.\.venv\Scripts\python.exe -m multispiral_slicer .\examples\r-seg1.stl `
  --layered-print --sleeve-print `
  --sleeve-height 5.0 --sleeve-wall-thickness 1.2 --sleeve-clearance 0.5 `
  --walls 3 --line-width 0.4 --layer-height 0.2 --first-layer-height 0.2 `
  --bottom-thickness 0 --infill-density 0 --top-layers 0 `
  --gcode-output .\output\r-seg1_a250.gcode
```

Ohne `--sleeve-print` wird keine Manschette hinzugefügt. Die automatische Z-Nullung bleibt aktiv. Nur mit `--keep-original-z` bleiben die ursprünglichen Z-Koordinaten erhalten.

## 6. Ausgabedateien und Prüfung

Für einen Auftrag entstehen:

- `.gcode`: vollständiger Druckauftrag,
- `.report.txt`: Schicht-, Pfad-, Füllungs-, Material- und Maschinenbereichsbericht.

Der Exporter prüft die unterstützten G-Code-Befehle, Bewegungsmodi und XYZ-Grenzen des A250-Profils. Diese Prüfung ist eine statische Syntax-/Grenzprüfung, keine Firmware-Simulation und keine Kollisionssimulation. Den G-Code vor dem Druck in Luban laden und Schichtvorschau sowie Position kontrollieren.

## 7. Wichtige Einschränkungen und Sicherheit

- Das A250-Profil verwendet 230 × 250 × 235 mm Bauraum und Marlin-kompatible Standardbefehle. Firmware-Verhalten und tatsächliche Koordinaten müssen am Gerät geprüft werden.
- Es wird keine nicht dokumentierte Purge-Line, Parkposition oder proprietäre Firmware-Makrosequenz erfunden.
- Der G-Code-Offset muss anhand der realen Druckbettposition verifiziert werden. Ein formal innerhalb des Bauraums liegender Auftrag ist nicht automatisch mechanisch kollisionsfrei.
- Ein nicht wasserdichtes Mesh wird nicht repariert. Der Schichtgenerator akzeptiert es nur, wenn die tatsächlich verwendeten Schichtschnitte geschlossen sind.
- Die Innenfüllung ist ein alternierendes 0/90-Grad-Raster; keine Gyroid-, Honeycomb- oder Support-Struktur.
- Die Deckhaut ist ein Raster innerhalb der obersten Modellschichten. Bei sehr dünnen, offenen oder topologisch ungewöhnlichen Modellen kann die gewünschte Oberflächenqualität abweichen.
- Vor dem ersten realen Druck langsam beginnen, Druck beobachten und bei Auffälligkeiten abbrechen.
