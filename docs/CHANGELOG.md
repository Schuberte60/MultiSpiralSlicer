## 2.2.0 – Schutz vor unvollständigen Spiral-Ausgaben
- Das stille Auswählen des längsten topologiestabilen Z-Abschnitts wurde entfernt.
- Wenn sich die Schnittkontur-Signatur im angeforderten Modellbereich ändert oder zeitweise keine geschlossene Kontur existiert, wird die Spiralverarbeitung mit einer konkreten Z-Bereichsdiagnose abgebrochen.
- Damit wird verhindert, dass aus einer komplexeren STL unbemerkt ein G-Code für nur einen Teil der Modellhöhe entsteht.
- Übergänge zwischen unterschiedlichen Kontur-Topologien sind noch nicht implementiert; solche Modelle werden bewusst nicht als druckbar ausgegeben.

## 2.1.0 – vollständiger A250-Druckauftrag

- Vollständige Startsequenz mit Homing, Bett-/Düsenheizung und Temperaturwartebefehlen.
- PLA-Standardprofil: Düse 205 °C, Heizbett 55 °C, Lüfter 100 %.
- Lüftersteuerung sowie saubere Druckabschluss- und Heizungsabschaltsequenz.
- Temperatur- und Lüfterparameter in CLI und Batchdatei einstellbar.
- Batchdatei erzeugt standardmäßig eine G-Code-Datei.
- Statische Prüfung erweitert um die unterstützten Maschinenbefehle.
- Keine automatische Purge-Line, Bettvermessung, Parkfahrt oder Firmware-Simulation.

## 2.0.0 – Final Release
- Versionsstand als konsolidierte Finalversion; alle bisherigen Funktionen 0.x/1.x bleiben erhalten.
- Ergänzt pfadfolgenabhängige Abstandsauswertung: Düsen-Kapselhülle einer späteren Werkzeugweg-Bahn wird gegen die Material-Kapselhülle früherer Bahnen geprüft.
- Bericht enthält Kandidatenzahl, minimalen Düsen-zu-vorherigem-Bead-Spalt, Paare unter Warnschwelle und mögliche Hüllenschnitte.
- Zwei Regressionstests sichern die Berücksichtigung der Druckreihenfolge und den Einfluss der zuvor gedruckten Bahnbreite.
- 49 automatisierte Tests bestanden; End-to-End-Test mit `schale_zackrand.stl` inklusive G-Code-Export und statischer G-Code-Prüfung erfolgreich.
- Grenzen bleiben ausdrücklich dokumentiert: Pfad- statt Segmentzeitmodell, keine Leerfahrts-/Retraktionskollisionen, keine Düsenkörper-/Gantry-Simulation und keine Druckfreigabe.

## 1.6.0
- Ersetzt die diskrete Stützpunkt-Abstandsdiagnose durch eine kontinuierliche 3D-Segmentabstandsprüfung zwischen unterschiedlichen Werkzeugweg-Pfaden.
- AABB-Sweep mit X-Sortierung sowie Y-/Z-Intervallfilterung erzeugt Kandidatenpaare; für jedes Kandidatenpaar wird der exakte Abstand endlicher 3D-Segmente berechnet.
- Kreuzungen und nahe Annäherungen zwischen Stützpunkten werden erfasst; Paare unterhalb der Warnschwelle können durch die Kandidatensuche nicht aufgrund grosser Stützpunktabstände übersehen werden.
- Berichte unterscheiden nun Segmente, Kandidatenpaare und Segmentpaare unterhalb der Schwelle.
- Weiterhin keine Berücksichtigung von Bahnbreite, Bauteilvolumen, Düse oder Gantry-Swept-Volumes; keine Kollisionsfreigabe.
- Alle bisherigen Funktionen bleiben erhalten.

## 1.4.0
- Neuer statischer G-Code-Parser für den vom Exporter verwendeten Marlin-Befehlssatz.
- Prüft unterstützte Befehle, numerische Werte, Vorschübe, absolute/relative XYZ- und E-Modi sowie alle erreichten XYZ-Positionen gegen den Bauraum.
- Erfasst Extrusions-, Leerfahrts-, Retraktions- und Unretract-Befehle sowie XYZ-Grenzen.
- Jeder neu exportierte G-Code wird nach dem Schreiben automatisch erneut eingelesen und validiert; bei Fehlern wird der Export als fehlgeschlagen gemeldet.
- Die Prüfung ist keine Firmware-Emulation, keine Düsen-/Bauteilkollisionsprüfung und keine Druckfreigabe.
- Bestehender G-Code-Export, Bodenfüllung, Spiralpfade und alle bisherigen Funktionen bleiben erhalten.

## 1.3.0
- Optionaler Marlin-kompatibler G-Code-Bewegungs-/Extrusionsblock.
- Absolute XYZ und wahlweise absolute/relative E-Ausgabe; segmentweise E-Werte.
- Konfigurierbare Retraktion und optionaler Z-Hop bei XY-Leerfahrten.
- Prüfung der XYZ-Koordinaten gegen den Snapmaker-A250-Bauraum vor dem Export.
- Kein Homing, Heizen, Leveling, Start-/Endmakro oder automatische Druckfreigabe.
- Neue G-Code- und Bauraumtests.

# Änderungsprotokoll

## 1.2.0
- Extrusionsberechnung je Werkzeugwegsegment mit E-Delta und kumuliertem E-Wert.
- Berücksichtigung von Bahnbreite, Schichthöhe, Filamentdurchmesser und Flow-Multiplikator.
- Materialvolumen und Filamentbedarf werden im Werkzeugwegbericht ausgewiesen.
- Weiterhin keine G-Code-Ausgabe, keine Retraktion und keine Maschinenfreigabe.

# Änderungsprotokoll

## 0.6.1
- Einstellbare Bodendicke von 0 bis maximal 2x Bahnbreite.
- 0 mm bedeutet: kein Boden / offener Boden.
- Die Spiral-Seitenwand beginnt oberhalb der reservierten Bodenzone.
- Die eigentliche Bodenfüllung bzw. deren G-Code ist noch nicht implementiert.

## 0.6.0
- Kontinuierliche Z-Interpolation für geometrische Spiralbahn-Kandidaten.


## 0.7.0
- Nicht-destruktive Mesh-Diagnose: Komponenten, offene und nicht-manifold Kanten, degenerierte Dreiecke, Wasserdichtigkeit und Orientierung.
- `hubspin.stl` als zweites Testmodell aufgenommen; `schale_zackrand.stl` bleibt erhalten.
- Materialabschätzung je Spiralpfad: 3D-Pfadlänge, angenähertes Bahnenvolumen und Filamentlänge.
- XY-Abstand zwischen Pfaden wird auf gleicher Höhe ausgewertet; dies ist eine geometrische Abstandsanalyse, keine Wandstärken- oder Kollisionsfreigabe.
- Greedy-Planung der Pfadreihenfolge mit ausgewiesenen XY-Leerfahrten; keine G-Code-Ausgabe.
- CLI-Parameter `--layer-height` und `--filament-diameter`; Batchdatei erlaubt Modellwahl über `MODEL_FILE`.
- Validator verwendet jetzt die tatsächliche Stützpunktzahl je Umlauf (256) statt eines veralteten festen Werts.
- 15 automatisierte Tests bestanden.


## 0.8.0
- Pfadabstände werden auf gemeinsamen Z-Höhen mit Minimum, P05, Median, P95 und Maximum ausgewertet.
- Zusätzliche Prozentanteile zeigen, wie häufig der Abstand unter, innerhalb oder über einem Toleranzband um die eingestellte Bahnbreite liegt (Standard ±20 %).
- Pfadpaare ohne gemeinsamen Z-Bereich werden ausdrücklich ausgewiesen.
- Die Auswertung bleibt eine geometrische Diagnose: Sie erkennt nicht automatisch, ob zwei Pfade benachbarte Wände, getrennte Konturen oder verschiedene Mesh-Komponenten darstellen.
- Bestehende Vorschau-, Mesh-, Material-, Übergangs- und Bodendicken-Funktionen bleiben erhalten.


## 0.9.0
- Konturen werden innerhalb stabiler Z-Abschnitte anhand von Wandnummer, Ringtyp, Schwerpunkt und Fläche zwischen benachbarten Schnitten zugeordnet.
- Pro Kontur-Track werden Schwerpunktbewegung, Flächenvariation und Zuordnungskosten ausgewiesen.
- Die Zuordnung bleibt eine Heuristik und ist keine topologische Identitätsgarantie.

## 1.0.0
- Tatsächliche geometrische Bodenfüllsegmente werden aus den STL-Schnittflächen der unteren Modellzone erzeugt.
- Bodenfülllinien werden auf die Materialkonturen geclippt; Innenaussparungen und getrennte Materialbereiche bleiben berücksichtigt.
- Füllrichtung wechselt schichtweise zwischen 0° und 90°.
- Einstellbarer Fülllinienabstand; Standardwert 0,9 × Bahnbreite.
- Bodenfüllung wird in der 3D-Vorschau dargestellt und in Pfadlänge, Volumen- und Filamentbedarf abgeschätzt.
- 22 automatisierte Tests bestanden.
- Weiterhin kein G-Code, keine Fahrwegplanung zwischen Bodenlinien, keine Kollisionsprüfung und keine Druckfreigabe.


## 1.1.0
- Neue Werkzeugwegplanung kombiniert Bodenfüllsegmente und Spiralpfade in einer geordneten Sequenz.
- Bodenbahnen werden pro Schicht mit einer Greedy-Nearest-Neighbor-Strategie sortiert; reversible Linien dürfen für kürzere Leerfahrten umgedreht werden.
- Spiralpfade werden nach Startpunktnähe sortiert, aber nicht umgedreht, damit Z-Verlauf und Umlaufrichtung erhalten bleiben.
- Jede Bahn erhält Start-/Endkoordinaten, Sequenznummer, Bahnlänge und vorgelagerte XY-Leerfahrt.
- Leerfahrten werden schematisch in der 3D-Vorschau dargestellt und im Textbericht einzeln ausgewiesen.
- Startposition für die Leerfahrtsumme ist vorläufig XY=(0,0); keine Maschinenpositionserkennung.
- 26 automatisierte Tests bestanden.
- Weiterhin kein G-Code, keine Retraktion, kein Z-Hop und keine Kollisionsfreigabe.

## 1.3.0
- Optional Marlin-style G-code motion/extrusion export from the combined toolpath.
- Absolute or relative E mode, per-segment E values, configurable retract and optional Z-hop.
- Snapmaker A250 XYZ build-volume validation before writing the file.
- Deliberately no homing, heating, probing, start/end macros or automatic print approval.
- New tests for bounds, extrusion mode, retract and Z-hop.

## 1.5.0
- Ergänzt eine 3D-Abstandsdiagnose zwischen getrennten Werkzeugweg-Pfaden auf Basis ihrer XYZ-Stützpunkte.
- Berichtet den kleinsten gefundenen inter-path Stützpunktabstand und die Anzahl der Punktpaare unter einer konfigurationsabhängigen Warnschwelle (max. 0,05 mm bzw. 25 % der Bahnbreite).
- Die Diagnose berücksichtigt XYZ-Abstände einschliesslich Höhenunterschiede und markiert nahe Pfadstützpunkte als Warnung.
- Explizite Einschränkung: keine kontinuierliche Segmentabstandsprüfung, keine Modell-/Düsen-/Gantry-Swept-Volume-Simulation und keine Kollisionsfreigabe.
- Alle bisherigen Funktionen, einschliesslich Bodenstärke 0..2x Bahnbreite, Helix-Z-Anstieg, Werkzeugwegplanung und optionalem G-Code-Export, bleiben erhalten.
- 40 automatisierte Tests bestanden.

## 1.7.0
- Erweiterte kontinuierliche 3D-Abstandsdiagnose: Bahnbreite wird als Bead-Kapselradius berücksichtigt.
- Düsendurchmesser wird zusätzlich als vereinfachte Düsenspitzen-Hülle gegen andere Bead-Bahnen geprüft.
- Ausgabe von Bead-Oberflächenabstand, Düsen-Bead-Abstand, Bead-Überlappungen und Hüllenschnitt-Paaren.
- CLI-Option `--nozzle-diameter` (Standard 0.4 mm); Snapmaker-A250-Profil entsprechend aktualisiert.
- Die Diagnose bleibt eine konservative Kapsel-Näherung und ersetzt keine Simulation von Druckreihenfolge, realer Bead-Querschnittsform, Düsenkörper oder Gantry.


## 1.7.0 – Bahnbreite und Düsenhülle
- Kontinuierliche Segmentabstände werden als Oberflächenabstände vereinfachter Bead-Kapseln bewertet.
- Die Düsenspitze wird mit dem konfigurierten Düsendurchmesser als Kapselhülle gegen andere Bead-Bahnen geprüft.
- Neue Kennwerte: minimaler Bead-Oberflächenspalt, minimaler Düsen-Bead-Spalt, Bead-Überlappungen und Düsenspitzen-Hüllenschnitte.
- Neue CLI-Option `--nozzle-diameter`; Batchdatei und Snapmaker-A250-Profil verwenden 0,4 mm.
- Keine vollständige Kollisionssimulation oder Druckfreigabe.
