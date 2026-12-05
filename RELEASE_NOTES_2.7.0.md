# MultiSpiralSlicer 2.7.0 – Rumpfsegment-Steckmanschette

- Neues Werkzeug `tools/create_segment_sleeve.py` für `r-seg1.stl`.
- Verschiebt das gesamte Segment so, dass die ursprüngliche Unterkante bei Z=0 liegt.
- Ergänzt am oberen Ende eine 5-mm-Steckmanschette entlang der größten geschlossenen Hauptkontur.
- Radiales Steckspiel ist je Seite einstellbar (Startwert 0,5 mm).
- Manschettenwandstärke ist einstellbar (Startwert 1,2 mm, entsprechend 3 × 0,4-mm-Slicer-Wandbahnen).
- Kleinere separate Konturen werden nicht als Manschettenpfad verwendet und bleiben im Originalmesh unverändert.
- Original-STL und erzeugtes STL sind im Paket enthalten.

## Geometriehinweis

Das Quell-STL ist kein wasserdichtes Gesamtmesh (59 Komponenten). Das Werkzeug repariert oder verschließt dieses Mesh nicht. Die neu erzeugte Manschette wird separat auf Wasserdichtheit geprüft. Vor dem Druck die STL in Luban prüfen.
