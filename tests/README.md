# Automatisierte Tests

Die Tests decken Mesh-/Konturgeometrie, kontinuierliche Spiral-Z-Interpolation,
Bodenfüllung und einstellbare Bodendicke, Werkzeugwegplanung, Extrusionsmodell,
G-Code-Export und statische G-Code-Validierung, kontinuierliche 3D-Segment-
und Bead-/Düsenhüllenprüfung sowie die pfadfolgenabhängige zeitliche
Abstandsdiagnose ab. In Version 2.0.0 bestehen 49 automatisierte Tests.

Ausführen im Projektordner:

```bat
.venv\Scripts\python.exe -m unittest discover -s tests -v
```
