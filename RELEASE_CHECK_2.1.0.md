# MultiSpiralSlicer 2.1.0 – Release-Prüfung

- Paketversion: 2.1.0.
- Snapmaker A250 PLA: Düse 205 °C, Heizbett 55 °C, Lüfter 100 %.
- Vollständige G-Code-Sequenz: G28, M140/M104, M190/M109, Druckbewegungen, M400, Heizungs-/Lüfterabschaltung, optional M84.
- Temperatur- und Lüfterparameter in CLI/Batch konfigurierbar.
- `python -m unittest discover -s tests -v`: 50 Tests bestanden.
- `python -m compileall -q src tests`: erfolgreich.
- CLI-Hilfe erfolgreich.
- G-Code-Erzeugung für `examples/schale_zackrand.stl` mit A250-Offset (115,125,0) und PLA-Werten durchgeführt; statische XYZ-/Befehlsprüfung erfolgreich.

## Grenzen / Inbetriebnahme

Keine automatische Bettvermessung/Bed-Mesh-Aktivierung, keine Purge-Line und keine Parkfahrt, da die konkreten A250-Firmwarebefehle und sicheren Koordinaten nicht verifiziert sind. Der statische Validator ist kein Firmware-Emulator. Die mitgelieferte Schalen-STL löst in der bestehenden geometrischen Pfad-/Abstandsanalyse Warnungen aus; der erzeugte G-Code ist daher ein überprüfbares Testartefakt und keine Druckfreigabe. Vor dem realen Druck G-Code-Viewer, Modellposition, Startsequenz, Firmware und Werkzeugwege prüfen.
