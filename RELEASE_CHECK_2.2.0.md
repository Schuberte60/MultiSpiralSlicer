# MultiSpiralSlicer 2.2.0 – Release-Prüfung

## Änderung

Die bisherige Auswahl des längsten topologiestabilen Z-Abschnitts wurde entfernt. Die Software bricht die Spiralverarbeitung ab, wenn im angeforderten Z-Bereich mehr als eine Kontur-Signatur oder ein Abschnitt ohne geschlossene Kontur auftritt. Dadurch wird kein G-Code für einen unbemerkten Teilbereich des Modells ausgegeben.

## Verifikation

- Unit-/Integrationstests: 52 Tests müssen vollständig bestehen.
- Referenzmodell `schale_zackrand.stl`: wird wegen wechselnder Kontur-Signaturen abgewiesen; keine G-Code-Datei wird erzeugt.
- Synthetisches Modell mit getrennten Z-Komponenten: wird ebenfalls abgewiesen.
- Zylindermodell mit stabiler Kontur: Spiralpfad-Generierung bleibt funktionsfähig.

## Bekannte Einschränkungen

- Keine allgemeine, geprüfte Übergangsstrategie zwischen Kontur-Topologieänderungen.
- `hubspin.stl` ist nicht wasserdicht und besteht aus mehreren Komponenten; vor einer Druckfreigabe sind Mesh-Reparatur und Koordinaten-/Orientierungsprüfung erforderlich.
- Der G-Code-Exporter ist weiterhin nur ein Marlin-artiger Ablauf. Firmware-spezifische Snapmaker-Start-/Endsequenzen, Purge-Line und physische Kollisionsfreigabe sind nicht bestätigt.
- Die vorhandenen G-Code-Ausgabedateien aus 2.1.0 sind historische Artefakte und kein freigegebener vollständiger Druckauftrag.

**Status: Sicherheitskorrektur getestet; kein FINAL-/Druckfreigabe-Release.**
