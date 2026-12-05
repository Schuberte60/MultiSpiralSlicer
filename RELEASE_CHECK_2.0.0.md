# MultiSpiralSlicer 2.0.0 – Release-Prüfung

Prüfdatum: 2026-12-04

## Ergebnis

- Versionskennung: `2.0.0` in `VERSION`, Paket und Snapmaker-A250-Profil.
- Automatisierte Tests: **49 bestanden, 0 fehlgeschlagen**.
- Python-Syntaxprüfung: `python -m compileall -q src tests` erfolgreich.
- CLI-Start und Argumenthilfe: `PYTHONPATH=src python -m multispiral_slicer --help` erfolgreich.
- Paketstruktur: `src/multispiral_slicer` und `tests` vorhanden.
- Testmodelle: `examples/schale_zackrand.stl` und `examples/hubspin.stl` vorhanden.
- Batch-Start: G-Code-Export standardmäßig deaktiviert (`EXPORT_GCODE=0`).

## Bewusste Grenzen

Dies ist ein getesteter Software-Release, keine Druckfreigabe. Die zeitabhängige Abstandsanalyse ist eine vereinfachte pfadfolgenabhängige Hüllenprüfung. Sie ist keine vollständige zeitaufgelöste Firmware-, Düsenkörper-, Bauteil- oder Gantry-Simulation. Der optionale G-Code ist ein Bewegungs-/Extrusionsblock und enthält keine Maschinen-Startsequenz, kein Homing und keine Heiz- oder Leveling-Befehle.

Vor einem realen Druck sind Modellposition und G-Code-Ursprung, Maschinenprofil, Start-/Endmakros, Firmware-Kompatibilität sowie der vollständige Bewegungsablauf in einer unabhängigen Drucksimulation zu prüfen.

## Testkommando

```bat
PYTHONPATH=src python -m unittest discover -s tests -v
```
