# Technischer Stand 1.0.0

## Bahn-Kandidaten
Für jede Z-Schnittebene werden Materialpolygone und Inset-Offsets berechnet. Die Konturstützpunkte werden nach Bogenlänge resampelt. Die Phasenlage aufeinanderfolgender Konturen wird über zyklische Verschiebung angenähert. Die Punkte werden mit der jeweiligen Z-Höhe zu 3D-Pfaden verbunden.

## Grenzen
- Die Zuordnung setzt über die Höhe konstante Konturanzahl und Sortierreihenfolge voraus. Bei Änderung wird abgebrochen.
- Die Phasenausrichtung ist eine geometrische Näherung, keine optimierte Naht-/Nahtlosigkeitsplanung.
- Keine Prüfung auf Hotend-Kollision, Wandumkippen, Überhang, Mindestquerschnitt oder Druckbett-Haftung.
- Keine G-Code-Ausgabe.
- Ein einzelner Extruder kann die Pfade nicht simultan drucken.

## Sicherheitsstatus
Nur Vorschau und Forschung. Nicht als druckfertige Bahn verwenden.


## Version 0.7.0 – Analyseumfang und Grenzen

Die Mesh-Diagnose verändert das STL nicht. Sie zählt getrennte Komponenten, Randkanten (Kanteninzidenz 1), nicht-manifold Kanten (Inzidenz >2) und degenerierte Dreiecke.

Für jeden Spiralpfad wird die räumliche 3D-Länge berechnet. Das Materialvolumen ist eine Näherung `Pfadlänge × Linienbreite × Schichthöhe`; daraus wird die äquivalente Länge von 1,75-mm-Filament abgeleitet. Reale Düsenbahnquerschnitte, Druckfaktor, Beschleunigung und Retraktion sind nicht modelliert.

Die Pfadabstände werden als XY-Abstand bei gleicher Z-Höhe ausgewertet. Bei getrennten Konturkomponenten kann dieser Wert einen geometrischen Abstand zwischen unabhängigen Objekten darstellen und darf nicht pauschal als Wandstärke interpretiert werden. Die Pfadreihenfolge ist eine einfache Greedy-Heuristik mit unveränderter Pfadrichtung. Sie ist keine Kollisionsprüfung.

Weiterhin nicht implementiert: tatsächliche Bodenfüllbahnen, Kollisionsprüfung, thermische/zeitliche Druckplanung und G-Code.


## Abstandsanalyse ab Version 0.8.0

Für jedes Paar erzeugter Spiralpfad-Kandidaten wird der XY-Abstand bei gleicher Z-Höhe ausgewertet. Der Bericht enthält Minimum, 5. Perzentil, Median, 95. Perzentil und Maximum. Zusätzlich wird der Anteil der Messpunkte unterhalb, innerhalb und oberhalb eines Toleranzbandes um die eingestellte Linienbreite ausgegeben (standardmäßig ±20 %).

Diese Statistik ist bewusst als Pfadabstand und nicht als Wandstärkenmessung bezeichnet. Derzeit ist nicht für jedes Pfadpaar bekannt, ob es tatsächlich benachbarte Wände derselben Materialkontur repräsentiert. Getrennte Konturen, Löcher und Mesh-Komponenten können ebenfalls miteinander verglichen werden. Die Kennwerte sind daher Warnindikatoren und keine Kollisions- oder Druckfreigabe.


## Bodenfüllung ab Version 1.0.0

Die Bodenfüllung wird für jede Schicht innerhalb der konfigurierten Bodendicke
aus einem horizontalen STL-Schnitt berechnet. Die Materialpolygone werden mit
parallelen Scanlinien geschnitten; nur die innerhalb der Polygone liegenden
Liniensegmente werden als XYZ-Pfadkandidaten übernommen. Innenlöcher und getrennte
Polygonbereiche bleiben durch die Shapely-Schnittoperation erhalten.

Die Füllrichtung wechselt schichtweise zwischen 0° und 90°. Der Standardabstand
zwischen Scanlinien beträgt 0,9 × Linienbreite. Bei nicht ganzzahliger Anzahl
von Schichthöhen wird die letzte Schicht auf die verbleibende Bodendicke begrenzt.

Jedes Füllsegment ist derzeit ein eigener Pfad. Es gibt keine optimierte
Verbindungsreihenfolge, keine Leerfahrten-/Retraktionsplanung, keine
Extrusionsbefehle und keine Kollisionsprüfung. Die Bodenfüllung ist damit eine
geometrische Bahnvorstufe und noch kein druckfertiger Werkzeugweg.


## Extrusionsberechnung ab 1.2.0
Für jedes Extrusionssegment wird die XYZ-Länge mit der vereinfachten Raupenquerschnittsfläche `Bahnbreite × Schichthöhe × Flow` multipliziert. Das Volumen wird durch den Filamentquerschnitt `π × (Filamentdurchmesser/2)²` dividiert. Daraus entstehen segmentweise E-Deltas sowie ein kumulierter E-Wert je Werkzeugbahn. Das ist eine geometrische Materialschätzung und noch keine druckfertige G-Code-Ausgabe.


## G-Code-Ausgabe ab 1.3.0

`multispiral_slicer.gcode` schreibt optional einen Marlin-kompatiblen Bewegungsblock. Vor dem Schreiben werden sämtliche Bahnkoordinaten gegen den A250-Bauraum 230 x 250 x 235 mm geprüft. Der Anwender muss die STL-zu-Drucker-Transformation als XYZ-Offset angeben; es erfolgt keine automatische Zentrierung.

Der Export verwendet G21, G90 und standardmäßig M82/G92 E0. E wird segmentweise aus Bahnlänge, Bahnenquerschnitt und Filamentquerschnitt berechnet. XY-Leerfahrten erhalten optional Retraktion und Z-Hop. Es werden keine Homing-, Heiz-, Leveling- oder Start-/Endmakros ausgegeben. Bauraumprüfung ist keine Kollisionsprüfung; Extrusionsmodell, Druckdynamik, Firmwareoptionen und reale Maschinenkonfiguration müssen vor einem Druck geprüft werden.


## Statische G-Code-Prüfung ab 1.4.0

Der Exporter liest die erzeugte Datei nach dem Schreiben erneut ein. Der Validator kontrolliert den unterstützten Marlin-Befehlssatz, endliche Zahlenwerte, positive Vorschübe, modale absolute/relative XYZ- und E-Koordinaten und den XYZ-Bauraum. Er zählt Extrusions-, Leerfahrts-, Retraktions- und Unretract-Befehle. Nicht unterstützte Befehle werden als Fehler gemeldet. Die Prüfung bildet weder die vollständige Firmware noch die reale Maschinenmechanik ab. Insbesondere gibt es weiterhin keine Düsen-/Bauteil- oder Gantry-Kollisionsprüfung und keine automatische Druckfreigabe.

## 3D-Abstandsdiagnose (Version 1.6.0)

`clearance.analyze_path_clearance()` vergleicht nun die vollständigen endlichen 3D-Segmente aufeinanderfolgender Stützpunkte zwischen unterschiedlichen Werkzeugweg-Schritten. Ein Sweep über die X-Ausdehnung der Segment-AABBs mit zusätzlicher Y-/Z-Intervallprüfung reduziert die Kandidatenmenge. Für jedes Kandidatenpaar wird der kürzeste Abstand der beiden endlichen Segmente berechnet. Dadurch werden auch Kreuzungen und nahe Annäherungen zwischen weit auseinanderliegenden Stützpunkten erkannt.

Die Kandidatensuche erfasst jedes Segmentpaar, dessen Abstand kleiner als die eingestellte Warnschwelle ist. Der ausgewiesene Minimalabstand ist der kleinste Abstand unter den erzeugten AABB-Kandidaten; falls kein Paar unter der Schwelle liegt, ist er nicht notwendigerweise der globale Abstand aller Pfadpaare. Die Diagnose bewertet Mittellinien, nicht die tatsächliche Material-/Düsen-/Maschinengeometrie. Sie ist ausdrücklich keine Kollisionsfreigabe.

### Abstandsdiagnose ab Version 1.7.0

Die kontinuierliche Segmentprüfung erweitert die Mittellinien-Distanz um vereinfachte
Kapselhüllen. Der extrudierte Strang wird mit Radius `Bahnbreite / 2` angenähert;
die Düsenspitze mit Radius `Düsendurchmesser / 2`. Ausgegeben werden der minimale
Bead-Oberflächenspalt sowie der minimale Abstand der Düsenspitzen-Hülle zu einer
anderen Bead-Hülle. Negative Bead-Abstände bedeuten geometrische Überlappung im
Kapselmodell. Negative Düsen-Bead-Abstände markieren eine mögliche Hüllenüberschneidung.

Das ist ausdrücklich keine Kollisionsfreigabe: Die tatsächliche abgeflachte
Extrusionsquerschnittsform, zeitliche Druckreihenfolge, Düsenkonus/-körper, Bauteil
als geschlossenes Volumen, Halter und Gantry werden nicht simuliert. Der
Düsendurchmesser ist über `--nozzle-diameter` einstellbar.


## Zeitabhängige Pfadfolgen-Prüfung (Final Release 2.0.0)

Die Einträge in `toolpath_plan["steps"]` bilden die geplante Reihenfolge der Extrusionspfade ab. Die Clearance-Analyse nutzt den Index eines Schrittes als Pfad-Reihenfolge. Für jedes räumlich relevante Segmentpaar unterschiedlicher Pfade wird der Pfad mit dem größeren Index als später gedruckte Bahn behandelt. Die Düsen-Kapselhülle der späteren Bahn wird mit der Bead-Kapselhülle des früheren Pfades verglichen. Der Bead-Radius stammt aus der Bahnbreite des früheren Pfades; der Düsenradius aus `nozzle_diameter / 2`.

Diese Prüfung berücksichtigt die Reihenfolge zwischen vollständigen Pfaden, nicht die genaue Zeitfolge einzelner Segmente innerhalb eines Pfades. Sie prüft keine Leerfahrten, Retraktionen oder Z-Hop-Bewegungen gegen bereits gedrucktes Material. Die Bead- und Düsenhüllen sind Kapsel-Näherungen. Düse, Heizblock, Lüfterkanal, Halter, Gantry, Bauteilvolumen und Firmware-Bewegungsdynamik werden nicht als 3D-Körper simuliert. Die Werte sind deshalb Warnindikatoren und keine Kollisionsfreigabe.


## Vollständiger Druckauftrag (2.1.0)

Bei gesetztem `--gcode-output` umschließt der Export den Werkzeugweg mit einer Marlin-Start-/Endsequenz. Standard-PLA: `M140 S55`, `M104 S205`, `M190 S55`, `M109 S205`. Homing erfolgt über `G28`. Der Lüfter wird mit `M106`/`M107` gesteuert. Am Ende folgen `M400`, `M104 S0`, `M140 S0`, `M107` und optional `M84`.

Die Sequenz enthält absichtlich keine G29-/Mesh-Probe, keine Purge-Line und keine Parkfahrt: dafür müssen die exakten Snapmaker-Firmwarebefehle und kollisionsfreien Koordinaten bekannt sein. Der statische Validator ist kein Firmware-Emulator.


## Sicherheitsgrenze ab Version 2.2.0

Die Spiralverarbeitung akzeptiert nur dann einen Werkzeugweg, wenn die Schnittkonturen über den gesamten angeforderten Z-Bereich eine durchgehend identische, nichtleere Topologie-Signatur besitzen. Ändert sich die Anzahl der Außen-/Innenkonturen oder verschwindet eine Schnittkontur, bricht die Verarbeitung mit den betroffenen Z-Intervallen ab. Es wird nicht mehr nur der längste stabile Teilbereich ausgewählt. Das ist eine bewusste Fail-Closed-Sicherung: Eine allgemeine, geometrisch sichere Verbindung zwischen unterschiedlichen Kontur-Topologien ist noch nicht implementiert.
