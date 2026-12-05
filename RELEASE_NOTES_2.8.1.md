# MultiSpiralSlicer 2.8.1

- Neuer eindeutiger CLI-Parameter `--travel-z-lift MM` für die Z-Anhebung bei XY-Leerfahrten.
- `--z-hop` bleibt als kompatibler Alias erhalten.
- Bewegungsreihenfolge: Retraktion, Z-Anhebung, XY-Leerfahrt, Absenken auf Ziel-Z, Unretract, nächste Druckbahn.
- Der Z-Bauraum wird weiterhin geprüft; ungültige Z-Anhebungen werden abgewiesen.
- Keine vorhandenen Slicer-Funktionen entfernt.
