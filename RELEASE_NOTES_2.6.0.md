# Release 2.6.0

## Neu
- Sparse Innenfüllung mit einstellbarer Dichte (0..100 %) und optional festem Linienabstand.
- Massive Deckhaut über eine einstellbare Anzahl oberster Schichten; eigener Linienabstand.
- Alternierende 0/90-Grad-Rasterausrichtung.
- Füllflächen werden um die Wandhülle inset-basiert begrenzt und mit dem Modellquerschnitt geschnitten.
- Werkzeugwegplanung integriert Boden, sparse Infill, Deckhaut und Wände schichtweise.
- Hubspin-A250-Batchdatei um Füllungsparameter erweitert.
- Deutsche Benutzerdokumentation mit PowerShell-Aufruf und Parameterreferenz.

## Erhalten
Spiralvorschau, Wandgenerierung, Bodenstärke 0..2x Linienbreite, Bodenfüllung, Innen-/Außen-Brim, Clearance-Analyse, G-Code-Start-/Endsequenz, A250-Grenzprüfung und bisherige Beispiele.

## Validierung
65 Unit-Tests erfolgreich. Hubspin-Beispielauftrag für 197 Schichten erzeugt und statisch geprüft. Keine Firmware-Simulation.
