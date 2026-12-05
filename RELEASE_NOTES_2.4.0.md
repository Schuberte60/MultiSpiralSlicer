# MultiSpiralSlicer 2.4.0 – A250 Layered G-code

## Neu
- Neuer schichtweiser Druckmodus `--layered-print`: konventionelle, geschlossene Wandkonturen für jede Ebene über die gesamte STL-Höhe.
- Werkzeugwege werden strikt nach aufsteigender Z-Höhe gruppiert; Optimierung der Leerfahrten erfolgt nur innerhalb derselben Ebene.
- Optionale Bodenfüllung bleibt über `--bottom-thickness` erhalten (0 = kein Boden; maximal 2 × Linienbreite).
- Vollständiger Marlin-kompatibler Druckauftrag: Homing, Heizbett- und Düsen-Solltemperaturen samt Wartebefehlen, Extruder-Nullung, Lüfter, Retraktion/Unretract, Extrusionsbewegungen und Abschaltung.
- A250-Bauraumprüfung (230 × 250 × 235 mm) und statische G-Code-Prüfung vor erfolgreicher Ausgabe.
- `run_spiral_preview.bat` erzeugt nun den schichtweisen A250-Druckauftrag statt den unvollständigen Spiralmodus als Druckauftrag zu verwenden.

## Grenzen – bitte vor dem Druck beachten
- Der Layer-Modus erzeugt Wandkonturen und optionale Bodenfüllung, aber derzeit keine Innenfüllung und keine Deckhaut.
- Die Spiralbahn bleibt als eigener experimenteller Modus erhalten; bei Topologieänderungen wird weiterhin sicher abgebrochen.
- Keine automatische Purge-Line, kein Bed-Mesh und keine proprietären Firmware-Makros: dafür fehlen verifizierte A250-Koordinaten bzw. Firmware-Informationen.
- Die statische Prüfung ist keine Firmware-Simulation und keine physische Kollisionsfreigabe. Vor dem ersten Druck Firmware, Nullpunkt, Werkzeugweg, Extrusionsmenge und mechanische Freigängigkeit prüfen.
- Nicht wasserdichte STL-Dateien werden im schichtweisen Druckmodus ohne automatische Reparatur abgewiesen.
