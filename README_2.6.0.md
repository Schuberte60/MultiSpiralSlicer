# MultiSpiralSlicer 2.6.0 – Snapmaker A250

Neu in 2.6.0: einstellbare sparse Innenfüllung (`--infill-density`, `--infill-spacing`) und massive Deckhaut (`--top-layers`, `--top-skin-spacing`). Boden, Wände und innen/außen Brim bleiben erhalten.

**Benutzerhandbuch:** `USER_MANUAL_DE.md` enthält Installation, Parameterreferenz und vollständige Aufrufbeispiele.

**Schnellstart:** `run_hubspin_a250.bat` erzeugt den Hubspin-Druckauftrag mit 15 % Innenfüllung, vier Deckhautschichten, 6 Außen- und 2 Innen-Brim-Schleifen sowie A250-PLA-Start-/Endsequenz.

Ausgabe: `output\hubspin_a250_pla_205_55.gcode` plus Prüfbericht. Vor dem Druck in Luban prüfen; statische G-Code-Prüfung ist keine Firmware- oder Kollisionssimulation.

## Neu in 2.7.0: Rumpfsegment mit Steckmanschette

Siehe `docs/STECKMANSCHETTE_RUMPFSEGMENT.md`. Das Werkzeug `tools/create_segment_sleeve.py` richtet `examples/r-seg1.stl` auf Z=0 aus und ergänzt am oberen Ende eine 5-mm-Manschette entlang der Hauptkontur. Startwerte: 0,5 mm radiales Spiel je Seite und 1,2 mm Manschettenwandstärke.
