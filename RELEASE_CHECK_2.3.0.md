# MultiSpiralSlicer 2.3.0 – Prüfprotokoll

- Version in `VERSION` und Python-Paket: 2.3.0.
- Gesamttests: 55 Tests erfolgreich.
- Neuer Test an einem wasserdichten Zylinder: geschlossene Wandkonturen auf allen erwarteten Schichtebenen; erste/letzte Z-Lage geprüft.
- Ungültige erste Schichthöhe wird abgewiesen.
- Modelle niedriger als die erste Schichthöhe werden nicht stillschweigend übersprungen.
- Sicherheitsverhalten aus 2.2.0 bleibt erhalten: Modelle mit wechselnder Spiral-Kontur-Topologie werden im Spiralmodus abgewiesen.

## Noch nicht erreicht

- Der neue Layer-Wandgenerator ist noch nicht mit einer vollständigen schichtweisen Werkzeugweg-Reihenfolge und dem G-Code-Exporter verbunden.
- Deshalb ist 2.3.0 weiterhin kein druckfertiges FINAL-Release.
- Firmware-spezifische Snapmaker-A250-Start-/Endsequenz, Purge-Line, Bed-Mesh und physische Kollisionsfreigabe sind weiterhin offen.
