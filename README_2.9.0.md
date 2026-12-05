# MultiSpiralSlicer 2.9.0 – Multi-Vase (mehrwandiger Vasenmodus)

Neuer, eigenständiger Modus `--multi-vase` (Modul `src/multispiral_slicer/multivase.py`).
Alle bisherigen Modi (`--layered-print`, `--spiral-preview`) bleiben unverändert.

## Bahnstrategie

Eine Düse kann mehrere Wände nicht gleichzeitig drucken. Die Wände werden deshalb pro Umlauf verschachtelt:

1. **Wand 1 (außen)** läuft als echte Helix: Z steigt pro Umlauf kontinuierlich um eine Schichthöhe. Jeder Umlauf beginnt exakt dort, wo der vorige endete. Die Außenhaut hat dadurch **keine Z-Naht und keine Stufe**.
2. Danach fährt die Düse auf gleicher Höhe nach innen und druckt **Wand 2..N als flache Ringe** auf der neuen Höhe. Deren Schichtwechsel liegt innen und ist von außen nicht sichtbar. Die Startpunkte der Innenwände sind um `--transition-length` versetzt.
3. Eine kurze Leerfahrt (ohne Retraktion, unter 2 mm) führt zurück zur Außenhelix.

Die Düsenhöhe steigt im Spiralteil streng monoton, sodass nie bereits gedrucktes Material über der Düsenspitze liegt. Das wird bei jedem Lauf geprüft.
Die Extrusion je Segment wird aus der tatsächlichen lokalen Schichtdicke berechnet. Daraus ergeben sich ein Keil am Spiralbeginn und ein auslaufender Abschlussring am oberen Rand.

## Geometrie

- Die Wände sind Innen-Offsets der **größten äußeren Schnittkontur** (Vasen-Semantik). Löcher und kleine Nebeninseln werden ignoriert und im Bericht gezählt.
- Der Spiralteil endet automatisch, wenn die Hauptkontur zerfällt (`--min-area-ratio`, Standard 0.5), wenn die Wände nicht mehr hineinpassen oder bei `--max-height`. Der Bericht nennt die Abbruchhöhe.
- Optional massive Bodenschichten (`--bottom-layers N`, ±45°-Raster).
- Ohne `--gcode-origin` wird das Modell mittig auf das A250-Bett (115/125) gelegt und Z-min auf 0 gesetzt.

## Konturreparatur und Überhang-Rampe (für Modelle wie r-seg1a)

| Parameter | Standard | Bedeutung |
|---|---:|---|
| `--gap-tolerance` | 0.3 mm | Schließt kleine Spalte zwischen Flächenstücken automatisch (r-seg1a: 0,08 mm). |
| `--bridge-openings` | 0 (aus) | Druckt echte Wandöffnungen bis zu dieser Breite gerade zu. Der Bericht nennt die Z-Bereiche, damit du sie danach öffnen kannst. |
| `--max-overhang-angle` | 0 (aus) | Begrenzt Einwärts-Stufen der Außenkontur auf diesen Winkel. Typisch ist 45°. Am Lufteinlass von r-seg1a entsteht so eine Rampe statt einer 11-mm-Stufe. |

| `--fill-missing-layers` | 0 (aus) | Höhenbänder ohne geschlossene Außenwand bis zu dieser Höhe (mm) werden aus der letzten und nächsten guten Kontur gemischt, statt den Druck abzubrechen. |

Empfehlung für R-Seg1_glatt: `--fill-missing-layers 10`.

Empfehlung für r-seg1a: `--bridge-openings 15 --max-overhang-angle 45`. Das STL selbst wird nicht verändert.

## Steck-/Klebemanschette oben oder unten

| Parameter | Standard | Bedeutung |
|---|---:|---|
| `--sleeve` | none | `top` = Manschette oben, `bottom` = unten (Segment wird um Manschette + Schulter angehoben) |
| `--sleeve-height` | 5.0 mm | Höhe der Manschette |
| `--sleeve-clearance` | 0.5 mm | Spiel je Seite; Einzug = Wände × Linienbreite + Spiel (Standard 1,7 mm) |
| `--sleeve-angle` | 45° | Neigung der Schulter zwischen Segment und Manschette |

Die Manschette ist so weit eingezogen, dass das Nachbarsegment (gleiche Wandzahl) darübergeschoben werden kann. Weil sie dadurch nicht auf den Segmentwänden aufliegt, druckt der Slicer eine schräge Schulter (rund 1,8 mm hoch). An der Fuge bleibt außen eine kleine Kerbe, die beim Kleben gefüllt wird.

## Aufruf

Doppelklick auf `run_multivase.bat` (Einstellungen am Anfang der Datei) oder:

```powershell
$env:PYTHONPATH = "$PWD\src"
.\.venv\Scripts\python.exe -m multispiral_slicer .\examples\schale_zackrand.stl --multi-vase `
  --walls 3 --line-width 0.4 --layer-height 0.2 --bottom-layers 0 `
  --print-speed 30 --nozzle-temperature 205 --bed-temperature 55 `
  --gcode-output .\output\schale_multivase.gcode
```

Ausgabe: `.gcode`, `.report.txt` und `_preview.png` (3D-Ansicht und X-Z-Schnitt an der Startstelle).

## Wichtige Parameter

| Parameter | Standard | Bedeutung |
|---|---:|---|
| `--walls` | 3 | Anzahl Wände (1..10) |
| `--line-width` / `--layer-height` | 0.4 / 0.2 | Bahnbreite / Steigung pro Umlauf |
| `--bottom-layers` | 0 | massive Bodenschichten |
| `--print-speed` / `--first-layer-speed` | 30 / 20 mm/s | Geschwindigkeiten |
| `--transition-length` | 0.8 mm | Versatz der Innenwand-Starts |
| `--start-angle` | 0° | Richtung der Startstelle (0 = +X) |
| `--max-height` | – | nur bis zu dieser Höhe drucken |
| `--no-top-taper` | aus | Abschlussring weglassen |

## Testergebnisse (Beispiele)

- `schale_zackrand.stl`: Spiralteil bis 41,2 mm, danach Abbruch, weil der Zackenrand in einzelne Zacken zerfällt. Rund 5,9 m Filament, etwa 98 min.
- `hubspin.stl`, 3 Bodenschichten: volle Höhe von 39,4 mm. Warnung wegen eines Wandversatzes von 0,54 mm ganz oben (steiler Übergang).
- `r-seg1.stl`, 3 Bodenschichten: volle Höhe von 60 mm, eine kleine Nebeninsel ignoriert. Rund 7,6 m Filament, etwa 130 min.

## Grenzen

- Statische G-Code-Prüfung (Bauraum, Befehlssatz), keine Firmware- oder Kollisionssimulation. Vor dem ersten Druck in Luban kontrollieren und den Druck beobachten.
- Keine Mindest-Schichtzeit oder Kühlpause. Bei sehr kleinen Querschnitten die Geschwindigkeit reduzieren.
- Modelle, deren Außenkontur sich in mehrere Teile aufspaltet, sind nur bis zur Aufspaltung druckbar.
