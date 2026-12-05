# Release-Prüfung 2.8.0

- [x] 69 Unit-Tests (einschließlich Z-Nullung und Manschette ein/aus)
- [x] Original `examples/r-seg1.stl` bleibt unverändert
- [x] G-Code-Integrationstest mit `--sleeve-print`
- [x] 325 Schichten für Segment inklusive 5-mm-Manschette
- [x] Z-min = 0 mm; Z-max = 65 mm
- [x] A250-Druckbereich innerhalb 250 × 250 mm
- [x] Heizbett, Düse, Lüfter und Retraktion im G-Code-Auftrag
- [ ] Physischer Passungstest mit dem nächsten Rumpfsegment steht aus

Der Ausgangsmesh ist weiterhin nicht wasserdicht. Die Schichtschnitte wurden bei der G-Code-Erzeugung erfolgreich verarbeitet; vor dem realen Druck ist die Schichtvorschau zu kontrollieren.
