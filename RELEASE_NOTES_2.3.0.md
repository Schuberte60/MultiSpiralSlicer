# MultiSpiralSlicer 2.3.0

## Neue Geometriefunktion: konventionelle Schichtkonturen

- Neue Funktion `layer_wall_candidates()` erzeugt geschlossene Wandkonturen auf regulären XY-Schichtebenen über die Modellhöhe.
- Erste Schichthöhe ist optional separat einstellbar; sie darf die reguläre Schichthöhe nicht überschreiten.
- Außen- und Innenringe sowie mehrere Materialbereiche werden aus den tatsächlichen STL-Schnitten übernommen.
- Die Funktion ist ausdrücklich von der kontinuierlichen Spiralverarbeitung getrennt. Sie behauptet nicht, Konturänderungen zu einer Helix verbinden zu können.
- Diese Funktion liefert derzeit Geometrie-Kandidaten und Metadaten, noch keinen eigenständig freigegebenen Layer-G-Code.

## Sicherheit / Status

- Die Sicherheitsprüfung aus 2.2.0 bleibt erhalten: Spiralverarbeitung bricht bei wechselnder Kontur-Topologie ab, statt nur einen Teilbereich auszugeben.
- Bodenfüllung, einstellbare Bodendicke (0 bis 2x Linienbreite), Spiralpfade, Abstandsdiagnose und G-Code-Export bleiben erhalten.
- Die neue Schichtkontur-Funktion ist ein geometrischer Baustein für einen expliziten konventionellen Schichtmodus. Sie wird nicht automatisch als Ersatz für den Spiralmodus verwendet.
