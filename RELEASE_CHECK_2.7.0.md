# Release-Prüfung 2.7.0

- Unit-Tests: 66 bestanden.
- `r-seg1.stl` eingelesen: 6.418 Dreiecke, 59 Komponenten, Quellmesh nicht wasserdicht.
- Hauptkontur am oberen Ende aus geschlossenem Schnitt bei Z=119,9 mm gewählt (Fläche ca. 3346,77 mm²).
- Modellunterkante nach Verschiebung: Z=0,000 mm.
- Manschettenoberkante: Z=65,000 mm.
- Manschettenhöhe: 5,0 mm.
- Radiales Spiel je Seite: 0,5 mm.
- Manschettenwandstärke: 1,2 mm.
- Manschettenring selbst wurde vor dem Zusammenführen als wasserdicht geprüft.
- Gesamtmesh bleibt erwartungsgemäß nicht wasserdicht, da das Quellmesh nicht wasserdicht ist und 59 getrennte Komponenten enthält. Keine automatische Reparatur vorgenommen.

Die Prüfung bestätigt Geometrieerzeugung und Koordinatenlage, nicht die Passung zu einem noch nicht vorliegenden Nachbarsegment. Vor dem Seriendruck ist ein kurzer Passungs-/Klebetest erforderlich.
