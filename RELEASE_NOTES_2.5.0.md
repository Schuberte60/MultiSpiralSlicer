# MultiSpiralSlicer 2.5.0

## Brim-Steuerung

- `--brim-outside N`: Anzahl der Brim-Schleifen ausserhalb der Materialkontur.
- `--brim-inside N`: Anzahl der Brim-Schleifen innerhalb der Materialkontur.
- `--brim-spacing MM`: Abstand zwischen Brim-Schleifen; Standard ist die Linienbreite.
- Beide Seiten sind unabhängig einstellbar; `0` deaktiviert die jeweilige Seite.
- Brim wird nur auf der ersten Schicht erzeugt und als echte extrudierte geschlossene Kontur ausgegeben.

## Mesh-Schnittprüfung

Ein nicht-wasserdichtes STL wird nicht pauschal verworfen. Der schichtweise Druck ist nur dann möglich, wenn jede verwendete Schichtebene geschlossene Schnittkonturen und Materialflächen liefert. Offene oder leere Schichten führen weiterhin zum Abbruch. Es erfolgt keine stille Mesh-Reparatur.

## Hubspin-Voreinstellung

`run_hubspin_a250.bat` erzeugt `output/hubspin_a250_pla_205_55.gcode` mit PLA 205/55 °C, 3 Wandbahnen, 6 Aussen-Brim-Linien und 2 Innen-Brim-Linien. Die Werte lassen sich am Anfang der BAT-Datei anpassen.

## Grenzen

Die Version erzeugt Wandbahnen und optionalen Bodenfüllpfad. Innenfüllung und Deckhaut sind weiterhin nicht implementiert. Die G-Code-Prüfung prüft Syntax und Bauraum, ersetzt aber keinen Firmware-Simulator oder beaufsichtigten Probedruck.
