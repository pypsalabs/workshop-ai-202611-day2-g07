# Baseline: Ausgangssituation des Modells und was angepasst wird

Backcast des deutschen Stromsystems 2025, Workshop-Gruppe. Stand 11. Dezember 2026, nach Arbeitsschritt
M1 (Diagnose). Das Modell ist bis hierher **nicht kalibriert**: Alle Zahlen stammen von der Baseline, wie
sie ausgegeben wurde. Die englische Fassung mit denselben Zahlen ist [REPORT.md](REPORT.md).

## Auf einen Blick

- **Die Baseline trifft die Höhe des Preises im Mittel, aber nicht seinen Verlauf.** Der mittlere absolute
  Fehler liegt bei 22,2 EUR/MWh im Januar und 18,7 im Juni. Der Preis ist zu flach. Negative Preise fehlen
  ganz, obwohl im Juni 32 Stunden beobachtet wurden.
- **Die Abregelung ist im Juni dreimal zu hoch** (736 statt 230 GWh), im Januar etwas zu niedrig (237
  statt 322 GWh).
- **Fünf Ursachen** haben wir gefunden: zu viel Wind und Solar im Modell, eine falsche Reihenfolge der
  Kraftwerke, Kraftwerke ohne Mindestlast, zu viel Export, und Solar wird im Netzlauf abgeregelt, was die
  Übertragungsnetzbetreiber kaum tun.
- **Daraus folgt der Plan:** zuerst Wind (M2), dann Kosten, Verfügbarkeit und Mindestbetrieb der
  Kraftwerke (M4), dann die Grenzen (M5), dann das Bietverhalten der Erneuerbaren (M3), zuletzt die
  Einsatzplanung der Kraftwerke (M6).

## 1. Ausgangssituation: was die Baseline ist

Das Modell ist PyPSA-Eur mit Deutschland in 100 Knoten und seinen neun Nachbarländern (Dänemark,
Niederlande, Belgien, Luxemburg, Frankreich, Schweiz, Österreich, Tschechien, Polen) mit je 1 bis 4
Knoten. Kraftwerkspark und Netz sind fest; es wird nichts zugebaut. Gelöst wird jeweils eine Woche
stündlich, mit zwei Tagen Vorlauf, die nicht bewertet werden.

Jede Woche wird zweimal gerechnet:

| Lauf | Netz | Wofür |
|---|---|---|
| **Marktlauf** | Deutschland und Luxemburg als eine Preiszone ohne innere Netzgrenzen, Grenzen zu den Nachbarn begrenzt | der Preis |
| **Netzlauf** | alle Leitungsgrenzen | die Abregelung |

Bewertet werden zwei Größen, so wie sie in `scripts/backcast/compute_metrics.py` festgelegt sind:

- **Preis:** Grenzpreis der deutschen Zone im Marktlauf, stündlich. Fehlermaß: mittlerer absoluter Fehler
  in EUR/MWh.
- **Abregelung:** nicht genutzter Wind- und Solarstrom in Deutschland im Netzlauf, abzüglich desselben im
  Marktlauf, stündlich und nicht unter null. Fehlermaß: mittlerer absoluter Fehler der Tagessummen in GWh.
  Beobachtet sind die Abregelungen, die die vier Übertragungsnetzbetreiber angeordnet haben.

Trainiert wird auf zwei Wochen, 6. bis 12. Januar und 23. bis 29. Juni 2025. Die Testwoche, 15. bis 21.
September 2025, bewerten nur die Organisatoren.

## 2. Was für die Baseline schon angepasst wurde

Die Organisatoren haben PyPSA-Eur nur dort geändert, wo ein Backcast von 2025 sonst nicht läuft:

| Bereich | Anpassung gegenüber PyPSA-Eur-Standard |
|---|---|
| Wetter und Last | Wetterjahr 2025 (ERA5, SARAH-3), Last 2025 von ENTSO-E |
| Kraftwerkspark und Netz | nur Bestand, keine geplanten Netzprojekte |
| CO2 | fester Preis von 74 EUR/t statt einer jährlichen Obergrenze |
| Lastabwurf | erlaubt zu 4000 EUR/MWh, damit jede Stunde lösbar ist |
| Kapazitäten | auf die Statistik 2025 skaliert (Energy-Charts, Mittel aus Ende 2024 und Ende 2025), siehe Tabelle |
| Kernkraft der Nachbarn | Verfügbarkeit von 2024 übernommen |

Installierte Leistung in Deutschland, GW:

| | Solar | Wind an Land | Wind auf See | Braunkohle | Steinkohle | Gas | Öl | Biomasse |
|---|---|---|---|---|---|---|---|---|
| PyPSA-Eur wie gebaut | 89,7 | 63,6 | 9,2 | 19,5 | 20,4 | 36,9 | 5,7 | 8,0 |
| Baseline (Statistik 2025) | 109,5 | 65,9 | 9,5 | 15,0 | 15,3 | 35,5 | 3,6 | 9,0 |

**Unverändert vom Standard** blieben unter anderem: Brennstoffpreise aus der Kostendatenbank für 2025 (Gas
42,9, Steinkohle 7,8, Braunkohle 7,9 EUR/MWh thermisch), Leitungen bis 70 % ihrer Nennleistung nutzbar,
Wind und Solar mit Grenzkosten nahe null, thermische Kraftwerke immer voll verfügbar, ohne Anfahrkosten
und ohne Mindestlast, keine Batterien.

## 3. Wie gut die Baseline ist

| | 6. bis 12. Januar | 23. bis 29. Juni |
|---|---|---|
| Preis, mittlerer absoluter Fehler, EUR/MWh | **22,2** | **18,7** |
| Preis im Mittel, Modell / beobachtet | 93,6 / 90,6 | 59,3 / 63,6 |
| Korrelation des Preises (stündlich) | 0,83 | 0,90 |
| Stunden mit negativem Preis, Modell / beobachtet | 0 / 0 | 0 / 32 |
| Abregelung, mittlerer absoluter Fehler, GWh pro Tag | **20,4** | **72,5** |
| Abregelung je Woche, Modell / beobachtet, GWh | 237 / 322 | 736 / 230 |
| Korrelation der Abregelung (täglich) | 0,81 | 0,71 |

![Preis im Juni](2025-06-23/prices.png)

Im Juni folgt der Modellpreis dem Tagesgang, bleibt aber in wenigen flachen Stufen (etwa 82 und 95
EUR/MWh) und fällt mittags nur auf 0 bis 20 EUR/MWh. Die beobachteten Abendspitzen bis 250 EUR/MWh und
die negativen Preise am Mittag fehlen.

![Abregelung nach Technologie](report/curtailment_split.png)

Im Januar stimmt der zeitliche Verlauf der Abregelung (Korrelation 0,81), die Menge ist etwas zu klein.
Im Juni regelt das Modell dreimal zu viel ab, und zwar aus allen drei Technologien. Allein Wind auf See
(277 GWh) übersteigt die gesamte beobachtete Abregelung.

*Hinweis:* Die Grafiken sind auf Englisch beschriftet: *model* = Modell, *observed* = beobachtet,
*measured* = gemessen, *market run* = Marktlauf, *grid run* = Netzlauf.

## 4. Warum: die Diagnose

### 4.1 Zu viel Wind und Solar im Modell

![Wind und Solar: verfügbar im Modell gegen gemessen](report/inputs_gap.png)

| | Januar | Juni |
|---|---|---|
| Wind auf See, verfügbar / gemessen | ×2,1 | ×2,1 |
| Wind an Land | ×1,3 | ×1,1 |
| Solar | ×2,6 | ×1,5 |

- **Wind auf See:** Das Modell läuft tagelang flach bei 8,4 von 9,5 GW. Ursachen laut Workshop-Unterlagen:
  ein Schwachwindanlagentyp, ein pauschaler Abschlag für Abschattung im Windpark, und die Hälfte der
  Leistung sitzt an Ostseeknoten. Veröffentlicht sind 1,8 GW in der Ostsee und 7,4 GW in der Nordsee
  (Deutsche WindGuard, Ende 2024), im Modell 4,9 GW Ostsee.
- **Wind an Land:** im Mittel fast richtig, aber zu spitz: am 6. Januar 56 GW im Modell gegen 44 GW
  gemessen.
- **Solar:** deutlich zu hoch. Ein Teil ist vermutlich Eigenverbrauch von Dachanlagen, der weder in der
  gemessenen Einspeisung noch in der Last von ENTSO-E steckt. Die Gruppe hat entschieden, Solar **nicht**
  anzupassen.
- Die gemessene Einspeisung ist nach Abregelung. Die Abregelung (322 und 230 GWh) erklärt aber nur einen
  kleinen Teil der Lücke.

### 4.2 Die falschen Kraftwerke laufen

![Kraftwerkseinsatz: Marktlauf gegen beobachtet](report/dispatch_gap.png)

- **Braunkohle läuft zu wenig:** 0,5 statt 1,4 TWh im Januar und **gar nicht** im Juni (beobachtet 0,9
  TWh, in jeder Stunde zwischen 2,5 und 9,9 GW; bestätigt mit einem zweiten Abruf bei Energy-Charts).
- **Steinkohle läuft zu viel:** 1,9 statt 0,8 TWh im Januar.
- **Grund:** Im Modell kostet Braunkohle 112 EUR/MWh und Steinkohle 89. Die Reihenfolge ist also
  vertauscht. Der Juni-Preis erreicht nie mehr als 96 EUR/MWh, deshalb kommt Braunkohle dort nie zum
  Zug. Die Wirkungsgrade sind dabei anlagengenau (0,33 bis 0,43, Mittel 0,356). Der Abstand kommt aus
  den Kostendaten: Braunkohle hat eine CO2-Intensität von 0,407 t je MWh Brennstoff, Steinkohle 0,336
  (bei 74 EUR/t der größte Teil), und der Brennstoffpreis ist für Braunkohle mit 7,9 EUR/MWh höher als für
  Steinkohle mit 7,8.
- **Gas läuft zu wenig:** 0,1 statt 1,3 TWh im Januar. Viel davon ist Kraft-Wärme-Kopplung, die an den
  Wärmebedarf gebunden ist; die gibt es im Modell nicht.
- **Biomasse läuft zu viel:** Bei 20 EUR/MWh läuft sie dauerhaft mit 9 GW, beobachtet sind etwa 5,5 GW.

### 4.3 Kraftwerke ohne Mindestlast

![Erzeugung nach Preisband](report/price_response.png)

Die Grafik zeigt die mittlere Erzeugung je Preisband: beobachtet nach beobachtetem Preis, Modell nach
Modellpreis.

| Juni, beobachtet, GW | ≤ 0 (34 h) | 0–50 (19 h) | 50–100 (80 h) | 100–150 (32 h) | > 150 (3 h) |
|---|---|---|---|---|---|
| Braunkohle | 2,9 | 4,1 | 5,6 | 8,0 | 9,7 |
| Steinkohle | 1,1 | 1,5 | 1,8 | 2,9 | 5,1 |
| Gas | 1,2 | 1,4 | 2,1 | 3,1 | 5,4 |
| Biomasse mit Abfall | 4,2 | 4,4 | 4,7 | 5,1 | 5,3 |
| Nettoimport | −11,1 | −4,2 | +1,8 | +5,1 | +12,0 |

- **In der Realität fahren alle thermischen Kraftwerke mit dem Preis gleitend hoch und gehen nie auf
  null.** Bei Preisen bis null liefen im Juni noch etwa 9 GW: Wärmekopplung, Industrie, Mindestlast,
  Regelleistung.
- **Im Modell werden ganze Blöcke an- und ausgeschaltet.** Die Mindestlast (`p_min_pu`) ist für alle
  thermischen Kraftwerke 0. Es gibt keine Anfahrkosten, keine Mindestlaufzeiten und keine
  Laständerungsgrenzen. Jeder Knoten fasst alle Anlagen eines Brennstoffs zu einem einzigen Block mit
  einem Wirkungsgrad zusammen.
- PyPSA-Eur liefert realistische Werte mit (`data/unit_commitment.csv`: Mindestlast Braunkohle 0,5,
  Gas-und-Dampf 0,45, Steinkohle 0,38), die Baseline nutzt sie aber nicht.
- Diese beobachteten Werte zeigen, *welche* Mechanismen fehlen. Sie dürfen **nicht** die Werte im Modell
  festlegen; das wäre eine Anpassung an die Trainingswochen.

### 4.4 Zu viel Export

![Nettoimport je Grenze](report/border_gap.png)

- Deutschland exportiert im Modell 1,6 TWh im Januar (beobachtet 0,4) und 0,6 TWh im Juni (beobachtet
  0,1). Mittags im Juni sind es bis zu 34,8 GW, beobachtet höchstens 15,1 GW.
- Die größten Abweichungen: Niederlande im Januar, Tschechien und Polen im Juni. Die Schweiz kehrt im Juni
  das Vorzeichen um.
- Grund: Die Nachbarn sind nur mit 1 bis 4 Knoten abgebildet, ihre inneren Netzgrenzen fehlen. Die volle
  Leistung aller Grenzleitungen ist nutzbar, zur Schweiz zum Beispiel 14 GW.
- Norwegen und Schweden (zusammen etwa 150 GWh Import pro Woche) sind nicht im Modell.

### 4.5 Solar wird im Netzlauf abgeregelt

Im Juni kommen 204 GWh der Modellabregelung aus Solar, in Mittagsspitzen bis 23 GW. Die beobachtete
Abregelung folgt dem Wind und hat keine Mittagsspitzen. Solaranlagen hängen überwiegend in den
Verteilnetzen, und deren Abregelung ist in den beobachteten Daten nicht enthalten.

## 5. Was angepasst wird

### 5.1 Entscheidungen der Gruppe

| Thema | Entscheidung |
|---|---|
| Solar-Abregelung | Das Modell soll im Netzlauf kein Solar abregeln (Übertragungsnetzbetreiber regeln Wind ab). Die bewertete Größe bleibt unverändert. |
| Solar-Angebot | wird nicht angepasst |
| Grenzen | Flüsse werden nicht nachgebildet; stattdessen `s_max_pu` je Grenze aus veröffentlichten Handelskapazitäten (NTC), getrennt für Winter und Sommer; die veröffentlichten Werte haben Vorrang |
| Reihenfolge | M5 (Grenzen) vor M3 (Bietverhalten), weil heute jeder Überschuss zu fast null Euro ins Ausland fließt |
| Braunkohle | zuerst die Kosten korrigieren, dann eine Mindestlast aus der Literatur als Übergang, die in M6 durch die Einsatzplanung ersetzt wird |
| Wind auf See | Leistung zuerst nach der veröffentlichten Aufteilung auf Nord- und Ostsee verschieben, dann die Kurven anpassen |

### 5.2 Die Schritte

| Reihenfolge | Schritt | Was angepasst wird | Ursache aus Abschnitt 4 |
|---|---|---|---|
| 1 | **M2 Wind** | Offshore-Leistung in die richtige See; je eine Kurve für Wind an Land und auf See, angepasst an die Windprognose der Übertragungsnetzbetreiber | 4.1 |
| 2 | **M4 Kraftwerke** | Brennstoff- und CO2-Preise 2025, Kostenstufen innerhalb eines Knotens; Verfügbarkeit (auch Biomasse); Mindestbetrieb aus dem Wärmebedarf; Übergangs-Mindestlast für Braunkohle | 4.2, 4.3 |
| 3 | **M5 Grenzen** | veröffentlichte saisonale NTC je Grenze; Exportgrenze bei viel Erneuerbaren | 4.4 |
| 4 | **M3 Bietverhalten** | ein Teil der Erneuerbaren speist unabhängig vom Preis ein, der andere bietet negativ; Solar wird im Netzlauf nur als letztes Mittel abgeregelt | 4.5, negative Preise |
| 5 | **M6 Einsatzplanung** | Mindestlast, Anfahrkosten, Mindestlaufzeiten; ersetzt die Übergangs-Mindestlast | 4.3, Abendspitzen |
| 6 | **M7 Abgabe** | Testwoche rechnen, Vorhersage abgeben | – |

Nach jedem Schritt: beide Wochen neu rechnen, Diagnose wiederholen, eine Zeile in der Punktetabelle
(`workshop/plan/README.md`). Werte kommen aus Quellen oder physikalischen Überlegungen, nicht aus dem
Durchprobieren gegen die Trainingswerte.

### 5.3 Stand

M1 ist abgeschlossen. M2 ist vorbereitet. Eine Vorrechnung zeigt: Die Verschiebung der Offshore-Leistung
allein senkt das verfügbare Offshore-Angebot nur um 2 bis 3 %. Der Faktor 2 steckt im Erzeugungsprofil;
die angepasste Kurve leistet die Hauptarbeit, die Verschiebung setzt die Einspeisung an die richtigen
Netzknoten. Mit der Verschiebung (M2, erster Teil) wurde im Arbeitsbereich bereits begonnen; ihre
Ergebnisse sind noch nicht ausgewertet.

## 6. Einschränkungen

- Die beobachtete Abregelung umfasst nur, was die Übertragungsnetzbetreiber angeordnet haben. Die
  Abregelung der Verteilnetzbetreiber (etwa ein Drittel) fehlt, und das Modell hat kein Verteilnetz.
- Die beobachtete Erzeugung ist die *öffentliche* Nettoerzeugung, ohne Eigenerzeugung der Industrie.
  Beobachtete Erzeugung plus Nettoimport liegt im Januar um etwa 0,7 TWh pro Woche unter der Last.
- Gemessene Wind- und Solareinspeisung ist nach Abregelung.
- Flüsse je Grenze dienen der Diagnose. Wer Leitungsgrenzen an sie anpasst, passt das Modell an diese
  zwei Wochen an.
- Für keinen Schritt wurden Daten der Testwoche verwendet.

## Anhang A: Grafiken je Woche

### 6. bis 12. Januar 2025

![Angebot Januar](2025-01-06/inputs.png)
![Erzeugungsmix Januar](2025-01-06/mix.png)
![Abregelung Januar](2025-01-06/curtailment.png)
![Preise Januar](2025-01-06/prices.png)
![Grenzen, Marktlauf, Januar](2025-01-06/borders_market.png)
![Grenzen, Netzlauf, Januar](2025-01-06/borders_grid.png)
![Grenzen, Wochensummen, Januar](2025-01-06/borders_weekly.png)

### 23. bis 29. Juni 2025

![Angebot Juni](2025-06-23/inputs.png)
![Erzeugungsmix Juni](2025-06-23/mix.png)
![Abregelung Juni](2025-06-23/curtailment.png)
![Preise Juni](2025-06-23/prices.png)
![Grenzen, Marktlauf, Juni](2025-06-23/borders_market.png)
![Grenzen, Netzlauf, Juni](2025-06-23/borders_grid.png)
![Grenzen, Wochensummen, Juni](2025-06-23/borders_weekly.png)

## Anhang B: Wie die Zahlen entstehen

| Größe | Modell | Beobachtet |
|---|---|---|
| Preis | Preis der Zone im Marktlauf, wie bewertet | Day-Ahead-Preis DE-LU (Bundesnetzagentur, SMARD.de) |
| Abregelung | Netzlauf minus Marktlauf je Technologie, nicht unter null | Redispatch der Übertragungsnetzbetreiber, „Einspeisung reduzieren“, erneuerbar (netztransparenz.de) |
| Verfügbares Wind- und Solarangebot | `p_max_pu · p_nom` der deutschen Anlagen | gemessene Einspeisung, Energy-Charts |
| Erzeugungsmix | Einsatz deutscher Kraftwerke und Speicher | öffentliche Nettoerzeugung, Energy-Charts |
| Nettoimport je Grenze | Fluss am deutschen Ende jeder Grenzleitung | Energy-Charts: Handelsflüsse und physikalische Flüsse |

**Prüfungen, alle bestanden:** Der Preis stimmt mit der Bewertungsdatei überein. Die Summe der
Abregelung stimmt mit der bewerteten überein (Januar exakt, Juni 739 gegen 736 GWh, weil hier je
Technologie und dort einmal über alle Träger auf null begrenzt wird). Die deutsche Energiebilanz geht in
beiden Läufen auf 0 MW auf, wenn die Leitungsverluste im Netzlauf mitgezählt werden (0,6 bis 0,8 GW).

**Hinweis:** Die Grafiken in diesem Ordner zeigen die Baseline. Spätere Schritte schreiben ihre Diagnose
in ihren eigenen Ordner (`diagnostics.py <ordner>`, `report.py <ordner>`), damit dieser Stand erhalten
bleibt.
