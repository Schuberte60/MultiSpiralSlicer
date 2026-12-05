# Release-Prüfung 2.4.0

- Basis: vollständiges vom Anwender bereitgestelltes Projekt 2.3.0; bestehende Module, Modelle, Tests und Dokumentation beibehalten.
- Python-Unittests: 57 Tests erfolgreich.
- Integration: `examples/schale_zackrand.stl`, wasserdichtes Mesh, 49.832 mm Modellhöhe.
- Schichten: 249; Z-Schnittlagen 0.100 bis 49.700 mm.
- Wandpfade: 2165; drei Wand-Offsets; Bodenpfade 0 bei eingestellter Bodendicke 0.
- Werkzeugweg: 2165 Schritte, 256892.8 mm Extrusionsweg.
- G-Code: vollständiger Export, 772447 Zeilen (vor erneutem Export nach Headeranpassung); XYZ-Minimum [64.503, 74.646, 0.1], Maximum [166.200, 175.404, 49.7] mm.
- Heizprofil: PLA, Bett 55 °C, Düse 205 °C, Lüfter 100 %.
- Exportfunktion führt statische G-Code-Prüfung und Bauraumprüfung durch.

## Einschränkung
Dies ist eine schichtweise Wand-/optionale Boden-Ausgabe, keine vollständige Allzweck-Slicer-Funktion: Innenfüllung und Deckhaut fehlen. Kein Bed-Mesh, keine Purge-Line und keine Firmware-Simulation. Kein unbeaufsichtigter Druckstart empfohlen.
