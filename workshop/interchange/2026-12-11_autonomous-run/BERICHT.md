# Backcast Deutschland 2025: Abschlussbericht des autonomen Makro-Schritts AUTO (Entwurf)

Workshop-Gruppe, Stand 11. Dezember 2026, etwa 14:25 UTC (letzter Commit `742f7e0`). **Entwurf:** Stellen
mit **[B3 FINAL]**, **[ENDSTAND]**, **[S6d]**, **[S1 OFFSHORE]**, **[B4b]** und **[TESTWOCHE]** werden
ergänzt, sobald die Läufe fertig und geprüft sind. Für diesen Bericht wurde kein Modell gerechnet. Jede
Zahl steht in der Datei, die in Klammern genannt ist. Pfade sind relativ zu diesem Ordner
(`workshop/interchange/2026-12-11_autonomous-run/`), sonst relativ zum Repository.

Der Bericht setzt den Bericht zur Ausgangslage fort ([BERICHT_M1.md](../2026-12-11_diagnostics/BERICHT_M1.md)):
Ausgangslage, dann was geändert wurde und warum, dann die Wirkung, zuletzt die offenen Punkte.

## Auf einen Blick

- **Die Abregelung im Januar passt seit dem Redispatch-Netzlauf (C2) im Verlauf.** Die
  Tageskorrelation liegt bei 0,93 (`val/01_start_C1C2/2025-01-06/metrics.csv`). Im Juni regelt das Modell
  weiter zu viel ab: 623 statt beobachtet 230 GWh im letzten geprüften Stand B2a (`B2a_on_B4/summary.csv`).
- **Die veröffentlichten NTC zur Schweiz und zu Dänemark (B4) halbieren fast den Gegenhandel im Juni:**
  1,38 → 0,87 TWh (`B2_on_C1C2/summary.csv`, `B4_ntc/summary.csv`).
- **Der Preisfehler hat sich kaum bewegt.** In der Kette ab dem Startstand C1/C2 geht der Januar von 25,8
  auf 24,3 EUR/MWh, der Juni bleibt bei 19,6 → 19,8 (`workshop/plan/README.md`, Punktetabelle). Das
  Modell hat in keinem Stand eine negative Preisstunde (beobachtet: Juni 32, Validierung Mai 41,
  August 6).
- **Auf den Validierungswochen wird es schlechter:** täglicher Preis-MAE 19,5 im Startstand C1/C2,
  22,9 nach B2 + B4 + B2a + B3 (Klassen) (`validation/01_start_C1C2_daily_weeks.csv`,
  `B3_classes/val_daily.csv`). Der Preis liegt im Mai und August deutlich zu tief. **[ENDSTAND]**
- **Wind:** Beide bisher bewerteten Optionen aus der Wetter-Zeitreihe (S0 offshore, S6 onshore) wurden
  nach der Regel verworfen. S6d (onshore) und die Offshore-Kette S1 laufen noch. **[S6d] [S1 OFFSHORE]**

## 1. Auftrag und Regeln

Der Auftrag steht in `workshop/plan/D_auftrag_autonom.md`. Er sollte ohne Rückfragen ablaufen, mit einer
weichen Zielgröße von etwa 90 Minuten. In drei parallelen Strängen: Daten (D1–D8), Wind aus der
Wetter-Zeitreihe (M2c, Optionen S0–S8) und Modellschritte B1–B9. Die Rollen übernahmen Subagenten
(Daten, Methode, Option, Entscheidung, Dokumentation, Review).

Die festen Regeln (Abschnitt 0 des Auftrags):

| Regel | Inhalt |
|---|---|
| Testwoche tabu | Nichts Beobachtetes vom 15. bis 21. September 2025. Jedes Abrufskript sperrt September 2025 (z. B. `../2026-12-11_validation/NOTES.md`, `../2026-12-11_plant-costs/NOTES.md`). |
| Keine Zahl erfinden | Jede Zahl hat eine Quelle oder steht als Annahme im Register `assumptions.csv` (A001–A151). |
| Nie an den Trainingswochen ausrichten | Trainingsscores werden notiert, entscheiden aber nichts (Regel 0.4). |
| Methode vor Ergebnis | Die Methodenblätter wurden vor dem ersten Ergebnis committet: `method_B3_B6/METHOD.md`, `method_B4/METHOD.md`, `../2026-12-11_wind-timeseries/METHOD.md` (Commits `4f8bcba`, `5a371fc`, `742f7e0`). |
| Alternativen nach Regel 0d | Modell: täglicher Preis-MAE auf den Validierungswochen, gepaart. Angenommen wird die erste Alternative, die nicht signifikant schlechter ist als die beste (mittlere Differenz < 2 Standardfehler). Bei Gleichstand gilt die einfachere. Wind: Kreuzvalidierung mit einem ausgelassenen Monat, Kriterien (a)–(d). Die Abregelung entscheidet nie. |
| Validierungswochen | Vorgesehen waren 10. März, 12. Mai, 18. August und 20. Oktober 2025. **Nach G1 sind es drei Wochen (21 Tage)**: Für die Oktoberwoche bräuchte man die Septemberpreise für Brennstoffe (`DECISIONS_GROUP.md` G1, Register A105). |
| Zurücknehmen | Nur bei technischem Versagen (Lösung bricht ab, Lastabwurf steigt um mehr als 1 GWh pro Woche). |

## 2. Ablauf und Bearbeitungsschritte

### 2.1 Zeitlicher Ablauf

Die Zeiten sind Commitzeiten in UTC (`git log`). Start war um 11:35 UTC (`START_TIME`).

| Strang | Ziel (Auftrag 0f) | Tatsächlich |
|---|---|---|
| D – Daten D1–D8 | Minute 0–30 | Commit `a3d7e63` um 11:45, also etwa 10 Minuten nach dem Start |
| W – Wind M2c | Minute 5–60 | Methodenblatt 11:43, S0 11:51, S6 12:00, S6d-Methodenblatt 14:23; S6d und S1 laufen noch **[S6d] [S1 OFFSHORE]** |
| M – Modell | Minute 5–75 | B1 11:46, B2 11:51; nach der Unterbrechung B2a 13:49, Zusammenführung mit C1/C2 14:06, B4 14:10, B2a auf B4 14:18; B3 und B4b laufen **[ENDSTAND]** |
| Abschluss | Minute 75–90 | dieser Entwurf; **[ENDSTAND]** |

Das Ziel von 90 Minuten ist deutlich überschritten. Das hat drei Gründe:

- **API-Budget:** Gegen 12:05 UTC brach der Lauf ab (HTTP 422 „Budget has been exceeded“). Dabei stoppte
  der Subagent für die Offshore-Kette S1a–S2 (`NOTES.md`, Commit `9b2ffe2`). Fortgesetzt wurde um
  13:45 UTC.
- **Fehlende Berechtigungen:** Die Shell war durch den Berechtigungsmodus gesperrt, als die
  Gruppenentscheidungen eingetragen wurden. A105–A113 wurden deshalb nachgetragen (`DECISIONS_GROUP.md`,
  letzte Zeile; `NOTES.md`).
- **Zusammenführung:** Während der Unterbrechung pushte das zweite Gruppenmitglied (u14) C1 und C2 sowie
  den M5-Plan. Die AUTO-Commits wurden darauf rebased, und Startstand sowie B2 wurden neu gerechnet
  (`NOTES.md`, „Zusammenführung mit C1/C2“; Register A114, A118).

### 2.2 Schritte

| Schritt | Inhalt | Status | Grund / Beleg |
|---|---|---|---|
| D1–D8 | Wetterauszug, Flottenwerte, Brennstoff/CO2, Wärmeindex, Kraftwerksparameter, NTC, Vermarktung der Erneuerbaren, Validierungspreise | **erledigt**, mit Lücken | Saisonale Verfügbarkeit der Thermik `not_found` (`../2026-12-11_heat-demand/NOTES.md`). NTC nur für CH und DK, die übrigen Grenzen sind flow-based (`../2026-12-11_ntc/NOTES.md`). Onshore-Nabenhöhe und spezifische Leistung `not_found` (A145). |
| Methodenblätter | M2c S0–S8, B3/B6, B4/B4b, S6d-Nachtrag | **erledigt** | vor dem ersten Ergebnis gepusht (`4f8bcba`, `5a371fc`, `742f7e0`) |
| Validierung Start (M2.3) | 4 Wochen, dann 3 Wochen nach G1 | **erledigt** | 21,8 bei 4 Wochen (`workshop/plan/README.md`), 19,7 bei 3 Wochen (`validation/00_start_daily_weeks.csv`) |
| B1 (M3b) | Solar im Netzlauf bei −1000 EUR/MWh | **überholt** durch C2 | Die Solar-Regel steckt jetzt im Redispatch (A115) |
| S0 (offshore Winter/Sommer) | gegen eine Jahreskurve | **verworfen nach Regel** | Kriterium (c) verfehlt (Aug/Okt 0,9575 > 0,9535 GW) (`../2026-12-11_wind-timeseries/cv/S0_summary.csv`) |
| S6 (onshore S6a–c) | Flottenkurve auf Nabenhöhe | **verworfen nach Regel** | RMSE 3,87 gegen 2,36 GW, (a)–(c) verfehlt (`cv/S6chain_summary.csv`, A104) |
| C1/C2 (u14) | keine Leitungsverluste; Netzlauf = Redispatch des Marktlaufs | **erledigt** (Gruppe) | Commits `4527552`, `24190f9`; Register A114–A117 |
| Startstand C1/C2 | Training und 3 Validierungswochen neu gerechnet | **erledigt** | `val/01_start_C1C2/`, Validierung 19,5 |
| B2 (M4.1) | Laufkosten aus Brennstoff- und CO2-Preisen 2025 des Vormonats | **erledigt** (neu auf C1/C2) | `B2_on_C1C2/`; die Zeile „vor C1/C2“ ist überholt |
| B4 (M5) | veröffentlichte NTC je Richtung als Netto-Austauschgrenze, nur im Marktlauf: CH 1146/3867 MW, DK 3500 MW | **erledigt**, Review | `B4_ntc/NOTES.md`; Register A120–A128, A140 |
| B2a | Müllverbrennung als Must-run (G2) | **erledigt** (neu auf B4), Review | `B2a_on_B4/`; Auslastungsfaktor nach G-Entscheidung nicht eingeführt (A141, A151) |
| B3 (M4.1) | Kostenstufen: (1) Klassen, (2) Einzelanlagen | gerechnet, **Review und Commit offen** **[B3 FINAL]** | `B3_compare.csv`: Klassen angenommen (erste qualifizierte Alternative) |
| B4b (M5b) | stündliches flow-based Market Coupling | **läuft** **[B4b]** | `workshop/flowbased.py`, `B4b_flowbased/test_flowbased.py` (nicht committet); Vergleich mit B4 nach 0d (A138) |
| S6d (G7) | onshore Flottenkurve, geglättet durch lognormale Streuung (1 Parameter) | **läuft** **[S6d]** | Methodennachtrag `742f7e0`, A142–A150 |
| S1 offshore (S1a–S1e, S2) | physikalische Offshore-Kette | **läuft / Ergebnisse liegen ungeprüft vor** **[S1 OFFSHORE]** | `cv/S1*_summary.csv` (nicht committet) |
| S3, S4, S5, S8 | weitere Windoptionen | **ausgelassen (Zeit)** **[ENDSTAND]** | Auftrag 0f erlaubt, S3, S4, S8.2 und S8.3 auszulassen |
| B5 | Verfügbarkeit (Biomasse 0,529; saisonale Thermik `not_found`) | offen **[ENDSTAND]** | `NOTES.md`, HANDOFF Punkt 4 |
| B6 | KWK-Mindestbetrieb, KWK-Anteil untere Grenze (G6) | offen **[ENDSTAND]** | Alternativen Index / Saisonwert nach 0d |
| B7 | Übergangs-Mindestlast Braunkohle | offen **[ENDSTAND]** | — |
| B8 | Gebotsgrenze der Erneuerbaren nach §51 EEG / Solarspitzengesetz (G4) | offen **[ENDSTAND]** | — |
| B9 | Wind-Redispatch-Kosten | **überholt** durch C2 (300 EUR/MWh); 300 gegen 595 offen für die Gruppe | A116; G5, G8 |

## 3. Gruppenentscheidungen

Aus `DECISIONS_GROUP.md`, Register A105–A113 und A151:

| # | Frage | Entscheidung |
|---|---|---|
| G1 | Oktoberwochen bräuchten Septemberpreise | Oktober entfällt; Validierung mit 3 Wochen und 21 Tagen |
| G2 | CO2-Kosten der Müllverbrennung | Müll ist Must-run (`p_min_pu = p_max_pu`), alle Länder, beide Läufe (B2a) |
| G3 | Grenzen | zuerst die offiziellen NTC (B4), dann flow-based aus der nodalen PTDF mit stündlichen GSK (B4b) |
| G4 | Gebotsgrenze der Erneuerbaren (B8) | nach den Regeln (§51 EEG, Solarspitzengesetz), nicht nach Testdaten |
| G5 | `C_REDISP` | 595 EUR/MWh (Redispatch 2.0, Faktor 10 × 59,5) |
| G6 | KWK-Anteil für B6 | untere Grenze (`low` in `plant_parameters.csv`) |
| G7 | Onshore nach der Verwerfung von S6 | vereinfachte Option S6d (geglättete Flottenkurve) |
| G8 | Redispatch (B9) | wie im PyPSA-Beispiel „scigrid-redispatch“ |
| A151 | Auslastungsfaktor für Müll (Review-Befund A141) | **kein Faktor**: Müll bleibt bei `p_max_pu = 1,0`, also 3,1 GW Dauerleistung in DE |

Folge von A151: Die Diagnosekategorie Biomasse (einschließlich Müll) liegt im Marktlauf um 1120 GWh
(Januar) und 981 GWh (Juni) pro Woche über der Beobachtung (`B2a_on_B4/diag/report/dispatch_gap.png`;
Leistungsmittel 12,1 / 10,5 GW gegen beobachtet 5,5 / 4,6 GW, A141).

## 4. Ergebnisse auf den Trainingswochen

### 4.1 Punktetabelle

Die gültige Kette ist Start C1/C2 → B2 → B4 → B2a → B3. Die Zeilen B2/B2a „vor C1/C2“ in
`workshop/plan/README.md` sind überholt und fehlen hier. Preis in EUR/MWh, Abregelung in GWh/Tag (MAE)
bzw. GWh pro Woche.

| Stand | Preis-MAE Jan | Preis-MAE Jun | Abweichung Jan / Jun | Abr.-MAE Jan | Abr.-MAE Jun | Abregelung Jan / Jun (beob. 322 / 230) | Gegenhandel Jan / Jun, TWh | Quelle |
|---|---|---|---|---|---|---|---|---|
| Baseline (M1) | 22,2 | 18,7 | – | 20,4 | 72,5 | – | – | README |
| Start C1/C2 | 25,8 | 19,6 | +8,1 / +2,7 | 15,0 | 66,9 | 224 / 697 | (C2-Zeile: 0,3 / 1,4) | `val/01_start_C1C2/*/metrics.csv`; README |
| + B2 Kosten 2025 | 25,2 | 20,5 | +9,1 / −1,1 | 19,1 | 66,4 | 188 / 693 | 0,48 / 1,38 | `B2_on_C1C2/summary.csv` |
| + B4 NTC CH/DK | 25,2 | 19,0 | +9,1 / −2,7 | 22,4 | 49,9 | 165 / 577 | 0,48 / 0,87 | `B4_ntc/summary.csv` |
| + B2a Müll Must-run | 24,3 | 19,8 | +7,7 / −7,3 | 17,9 | 56,2 | 196 / 623 | 0,51 / 0,94 | `B2a_on_B4/summary.csv` |
| + B3 Klassen (vorläufig) **[B3 FINAL]** | 24,2 | 19,9 | +7,9 / −7,4 | 18,1 | 58,6 | 198 / 640 | **[B3 FINAL]** | `B3_classes/weeks/*/metrics.csv` (nicht committet) |
| Endstand **[ENDSTAND]** | | | | | | | | |

In jedem Stand gilt (Quellen wie in der Tabelle):

- **Negative Preisstunden:** 0 im Modell, beobachtet 0 im Januar und 32 im Juni.
- **Lastabwurf:** 604,8 MWh im Januar in beiden Läufen, nach README alles im Ausland; 0 im Juni.
- **Energiebilanz:** DE geht in beiden Läufen auf (0 MW, `B4_ntc/NOTES.md`).

Gegenhandel wird über alle gelösten Stunden einschließlich der zwei Vorlauftage summiert (A140).

![Kalibrierpfad bis B4](bericht/fig_scores.png)

*Die Grafik reicht bis B4 (`bericht/score_path.csv`). B2a, B3 und der Endstand fehlen noch:
**[ENDSTAND]**.*

### 4.2 Was die Schritte bewirkt haben

- **C2 (Redispatch).** Die Abregelung im Januar kehrt zurück: 224 GWh, Tageskorrelation 0,93. Im Juni
  steigt sie auf 697 GWh, weil der Marktlauf alle Grenzleitungen gleichzeitig auslastet. Daraus entsteht
  Gegenhandel von 1,4 TWh (README, C2-Zeile).
- **B2 (Kosten).** Braunkohle ist jetzt billiger als Steinkohle: im Januar 90 gegen 103 EUR/MWh, Mittel
  über alle Generatoren (README, B2-Zeile). Der Preisfehler bleibt fast gleich.
- **B4 (NTC).** Die Grenzen binden: CH 158 h, DK 76 h im Januar (README, B4-Zeile). Der Juni-Gegenhandel
  sinkt auf 0,87 TWh, die Juni-Abregelung auf 577 GWh. An der Schweizer Grenze kehrt sich der Handel um.
  Im Januar importiert DE im Marktlauf, beobachtet ist ein Export. Abweichung +312 GWh im Januar und +464
  GWh im Juni, Import positiv (`B4_ntc/diag/report/border_gap.png`). Die Richtungsablesung der ElCom-Karte
  ist ungeprüft (A127).
- **B2a (Müll).** Durch 3,1 GW Dauerleistung sinkt der Preis: Die Juni-Abweichung geht von −2,7 auf
  −7,3 EUR/MWh, die Juni-Abregelung steigt auf 623 GWh (`B2a_on_B4/summary.csv`).
- **B3 (Klassen).** Gegenüber B2a ändert sich auf den Trainingswochen wenig (Tabelle oben, vorläufig).
  **[B3 FINAL]**

![Abweichung je Grenze nach B4](B4_ntc/diag/report/border_gap.png)

![Einsatz in DE nach B2a](B2a_on_B4/diag/report/dispatch_gap.png)

![Abregelung nach Technologie nach B2a](B2a_on_B4/diag/report/curtailment_split.png)

![Preisantwort nach B2a](B2a_on_B4/diag/report/price_response.png)

Die Grafiken je Woche liegen in `B2_on_C1C2/diag/`, `B4_ntc/diag/` und `B2a_on_B4/diag/` (Unterordner je
Woche). **[ENDSTAND]**: Grafiken des Endstands einbinden.

## 5. Validierung (3 Wochen, 21 Tage, täglicher Preis-MAE)

| Stand | März | Mai | August | Mittel (21 Tage) | Abweichung März / Mai / Aug | Quelle |
|---|---|---|---|---|---|---|
| Start M2.3 | 18,4 | 23,6 | 17,1 | 19,7 | −11,5 / −7,0 / −6,6 | `validation/00_start_daily_weeks.csv` |
| Start C1/C2 | 18,6 | 22,8 | 17,0 | **19,5** | −11,8 / −5,5 / −4,5 | `validation/01_start_C1C2_daily_weeks.csv` |
| B2+B4+B2a+B3 Klassen | 18,5 | 28,8 | 21,2 | **22,9** | −4,2 / −16,4 / −14,7 | `B3_classes/val_daily.csv`, `B3_classes/val_daily_weeks.csv` |
| B2+B4+B2a+B3 Einzelanlagen | 18,6 | 28,7 | 21,3 | 22,9 | −4,1 / −16,2 / −14,8 | `B3_units/val_daily_weeks.csv` (nicht committet) **[B3 FINAL]** |
| Endstand **[ENDSTAND]** | | | | | | |

Negative Preisstunden: Das Modell hat in keinem Stand eine. Beobachtet sind 0 im März, 41 im Mai und 6
im August (dieselben Dateien).

**Vergleich B3 nach Regel 0d** (`B3_compare.csv`, vorläufig): Klassen 22,915, Einzelanlagen 22,905.
Die Differenz ist 0,01 bei einem Standardfehler von 0,035. Klassen ist als erste qualifizierte
Alternative angenommen. **[B3 FINAL]**: nach Review und Commit bestätigen.

**Lesart.** B2, B4 und B2a wurden einzeln nicht auf den Validierungswochen gerechnet (Auftrag 0f). Die
Verschlechterung von 19,5 auf 22,9 lässt sich deshalb keinem Schritt allein zuordnen. Sie kommt aus Mai
und August. Dort liegt der Modellpreis 16 bzw. 15 EUR/MWh unter der Beobachtung, vorher waren es 5 bzw.
4. Im März wird die Abweichung dagegen kleiner (−11,8 → −4,2). Vermutete Ursache ist der volle
Must-run der Müllverbrennung (A141, A151). Er drückt im Training den Juni-Preis um 4,6 EUR/MWh
(`B4_ntc/summary.csv` gegen `B2a_on_B4/summary.csv`). Das ist eine Vermutung und nicht getrennt geprüft.

## 6. Wind (M2c)

Die Quellen sind `../2026-12-11_wind-timeseries/NOTES.md` und `cv/`. Die Kreuzvalidierung lässt jeweils
einen Monat aus 2025 ohne September aus (11 Falten). Referenz ist die Kurve auf `p_max_pu` aus M2.3.

| Option | Ergebnis | Entscheidung |
|---|---|---|
| S0 offshore: Winter/Sommer-Stufe gegen eine Jahreskurve | RMSE 0,913 gegen 0,966 GW, d = −0,053 (SE 0,025); Aug/Okt 0,9575 gegen 0,9535 | **verworfen nach Regel** (c) (`cv/S0_summary.csv`). Bleibt nichts übrig, bekommt offshore eine Jahreskurve (HANDOFF Punkt 9). |
| S6 onshore: Kette S6a → S6b → S6c | Kette = S6a; RMSE 3,87 gegen 2,36 GW, Korrelation 0,946 gegen 0,955 | **verworfen nach Regel** (a)–(c); f_on bleibt (`cv/S6chain_summary.csv`, A104) |
| S6d onshore (G7): Flottenkurve mit lognormalem Streufaktor, σ ∈ [0,05; 0,50] | **[S6d]** | **[S6d]** (Regel: A143, A149) |
| S1 offshore (S1a–S1e, S2) | **[S1 OFFSHORE]** (`cv/S1*_summary.csv`, nicht committet) | **[S1 OFFSHORE]** |
| Übernahme ins Modell | **[ENDSTAND]** | eigene Score-Zeile und Validierung (Auftrag 0f) |

![S0 offshore](../2026-12-11_wind-timeseries/cv/S0.png)

![S6 onshore](../2026-12-11_wind-timeseries/cv/S6.png)

## 7. Testwoche

**[TESTWOCHE]**: Abgabe `workshop/submission/2025-09-15.csv` mit
`pixi run snakemake backcast_test -c4 --configfile config/config.backcast.yaml` (HANDOFF Punkt 11).
Nachtragen: Modellstand (`STEPS`, B3-Variante, Wind), verwendete Brennstoffpreise (August, B2) und
Prüfungen (Lastabwurf, Energiebilanz). Für keinen Schritt wurden beobachtete Daten der Testwoche
abgerufen oder geöffnet. Das CH-NTC ist ein Jahresmittel 2025, in dem der September enthalten ist. Es
ist eine vor der Auktion veröffentlichte Handelsgrenze und damit erlaubt (A126).

## 8. Offene Punkte

| Für | Punkt | Beleg |
|---|---|---|
| Gruppe | **B9: Abregelkosten Wind 300 (C2) oder 595 EUR/MWh (G5)** | A116 |
| Gruppe | **Müll:** voller Must-run nach A151; Biomasse + Müll liegt deutlich über der Beobachtung, vermutlich Hauptursache der negativen Preisabweichung im Mai, Juni und August | A141, A151, Abschnitt 5 |
| Gruppe / M5 | **CH-NTC-Richtung:** Die Ablesung der ElCom-Karte (DE→CH 1146, CH→DE 3867) ist ungeprüft. Im Modell kehrt sich der Handel mit CH um. | A127, `../2026-12-11_ntc/NOTES.md` A4 |
| M5b / B4b | **Flow-based-Grenzen ohne NTC:** AT, BE, CZ, FR, NL, PL bleiben bei 0,7. B4b ist der Weg dorthin. Offen sind FRM 10 % ohne Primärquelle (A132) und die nicht geprüfte Fundstelle der CNE-Auswahlregel (A133). | A129–A139; **[B4b]** |
| Wind | **Onshore-Flottenwerte** (Nabenhöhe, spezifische Leistung) `not_found`; Ersatzturbine V112 80 m | A145; **[S6d]** |
| M4 rest | B5–B8 noch nicht gerechnet. Erst B6–B8 können negative Preise erzeugen. Saisonale Verfügbarkeit der Thermik `not_found`. | Abschnitt 2.2 |
| M6 | Einsatzplanung (ersetzt B7), außerhalb von AUTO | `D_auftrag_autonom.md`, Umfang |
| M7 | Validierung nach der Wind-Übernahme, Testwoche, Abgabe | **[TESTWOCHE]** |
| Doku | In der Punktetabelle `workshop/plan/README.md` steht B4 doppelt (zwei Zeilen mit denselben Werten). Die Zeilen B2/B2a „vor C1/C2“ sind als überholt zu kennzeichnen. | README, Score table |
| Prüfung | Offene Review-Befunde B1 (minor): Wortlaut „grid-caused“; mit B8 `protect_solar_in_grid_run` zuletzt aufrufen | `HANDOFF.md` |

## 9. Einschränkungen

- Die Trainingswochen prüfen den Wind nicht unabhängig, weil sie in der Stichprobe der Windkurven liegen.
- Die beobachtete Abregelung enthält nur den Redispatch der Übertragungsnetzbetreiber.
- Norwegen und Schweden fehlen im Modell (`B4_ntc/diag/report/border_gap.png`, Fußnote).
- Die Validierungsfenster laufen von Montag 00:00 UTC an, die Trainingsdateien von Sonntag 23:00 UTC an.
  Der Versatz beträgt 1–2 h (`../2026-12-11_validation/NOTES.md`).

---

## Nachtrag Endstand (2026-12-11, ~14:35 UTC; ersetzt die Platzhalter)

- **[B3 FINAL]** Angenommen nach Regel 0d: Alternative (1) „classes“ (Validierung 22,915 vs. „units“
  22,905 EUR/MWh, d̄ 0,01, SE 0,035; `B3_compare.csv`). Endstand = Start C1/C2 → B2 → B4 → B2a → B3.
- **[ENDSTAND]** Training (`B3_final/summary.csv`): Preis-MAE Jan 24,2 / Jun 19,9 EUR/MWh,
  Abregelungs-MAE 18,1 / 58,0 GWh/Tag, Abregelung 197 / 636 GWh (beobachtet 322 / 230), Gegenhandel
  0,52 / 0,93 TWh, 0 negative Preisstunden (beobachtet Juni 32), Lastabwurf nur im Ausland (605 MWh Jan).
  Validierung 3 Wochen: 22,9 EUR/MWh (Start C1/C2: 19,5); Abweichung vor allem negativ im Mai/August.
  B5–B8 nicht ausgeführt (ausgelassen, Zeit/Budget auf Wunsch der Gruppe, Ergebnisse vorbereiten).
- **[S1 OFFSHORE]** Kette S1a–S1b–S1e und S2 nach Regel verworfen; Offshore-Kurve f_off bleibt (A152);
  Zeitversatz −1 h offen (A153). Die nach S0 vorgesehene Umstellung offshore auf eine Jahreskurve ist
  nicht mehr ins Modell übernommen (Zeit); das Modell nutzt weiter die Winter-/Sommerkurve von M2.3.
- **[S6d]** Methodenblatt fertig (METHOD.md Abschnitt 12), Bewertung abgebrochen (API-Budget). Onshore bleibt f_on.
- **[B4b]** Flow-based-Modul in Arbeit gewesen, nicht übernommen (nicht fertig/geprüft). B4 (NTC) bleibt.
- **[TESTWOCHE]** `workshop/submission/2025-09-15.csv`: 168 h UTC, `backcast_test` mit dem Endstand,
  Brennstoffpreise August 2025, keine beobachteten Daten der Testwoche. Mittlerer Preis 34,9 EUR/MWh
  (0 bis 86,9), Abregelung 647 GWh. Grafik `B3_final/testweek_comparison.png` (nur Modelllinien).
  Vorsicht: In den Validierungswochen lag der Modellpreis im Sommer 15 EUR/MWh zu niedrig; die
  Testwoche ist eher unterschätzt.
- Präsentation: `bericht/praesentation_B4.pptx` (Stand B4, aus einer parallelen Sitzung); Endstand B3
  und Testwoche stehen nur in diesem Nachtrag und in der Punktetabelle.
