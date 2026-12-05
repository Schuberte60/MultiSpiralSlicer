# MultiSpiralSlicer 2.0.0 – Final Release

## Inhalt
- Kontinuierliche Z-Interpolation der Spiralbahnen.
- Mehrwandkonturen und Kontur-Track-Zuordnung.
- Einstellbare Bodendicke von 0 bis maximal 2 × Bahnbreite; 0 bedeutet offener Boden.
- Geclippte Bodenfüllung und geordnete kombinierte Werkzeugwege.
- Material-/Filamentabschätzung und segmentweise Extrusionswerte.
- Optionaler Marlin-Bewegungs-/Extrusionsblock mit Bauraumprüfung und statischem G-Code-Validator.
- Kontinuierliche 3D-Segmentabstandsdiagnose mit vereinfachten Bead-/Düsenhüllen.
- Pfadfolgenabhängige Düsen-zu-vorherigem-Material-Prüfung.

## Verifikation
- 49 automatisierte Unit-Tests bestanden.
- End-to-End-Lauf mit `examples/schale_zackrand.stl` erfolgreich.
- 453 Werkzeugwegpfade, 38.021 Stützpunkte, 37.568 Segmente.
- 38.936 G-Code-Zeilen erzeugt; statische Prüfung erfolgreich.

## Wichtige Einschränkung
Dies ist eine finale Projekt-/Referenzversion, aber keine zertifizierte Druckfreigabe. Es gibt keine vollständige Firmware-Simulation und keine vollständige 3D-Kollisionsprüfung von Düse, Heizblock, Halter oder Gantry. Vor einem realen Druck sind Modellposition, Maschinenursprung, Start-/Endmakros, Temperaturen, Firmware, Extrusionskalibrierung und kompletter Werkzeugweg extern zu prüfen.
