# Autonomer Makro-Auftrag: Daten sammeln und die entschiedenen Modellschritte ausführen

**Dieser Auftrag läuft ohne Rückfragen und ohne Abstimmung.** Alle Entscheidungen sind vorab getroffen.
Wo eine Regel nicht greift, gilt die Ersatzregel. Wo auch die nicht greift, wird der Teil übersprungen,
dokumentiert und mit dem nächsten weitergemacht. Am Ende steht ein Bericht, keine Frage.

Startzeile für den Chat:

> Lies `AGENTS.md`, `workshop/BACKCAST.md`, `workshop/plan/README.md` und
> `workshop/plan/D_auftrag_autonom.md` und führe den autonomen Auftrag vollständig aus, ohne Rückfragen.

Umfang: Phase A sammelt Daten (Teil D). Phase B setzt die bereits entschiedenen Modellschritte um: M3b,
M4.1, M5 (ohne Exportgrenze), den Rest von M4 und M3a/3b. Nach jedem Modellschritt wird die M1-Diagnose
neu erzeugt. **Nicht** Teil des Auftrags: M6 (Einsatzplanung, ändert den gemeinsamen Workflow), die
Exportgrenze aus M5, die offenen Optionen aus den M2-Notizen, M7 (Abgabe).

## 0. Feste Regeln

1. **Keine Rückfragen.** Unklarheit → die hier festgelegte Wahl treffen, in NOTES.md unter
   „Entscheidungen“ mit Grund festhalten, weitermachen.
2. **Testwoche tabu:** nichts Beobachtetes von 15.–21. September 2025 abrufen oder öffnen (Preise,
   Flüsse, Erzeugung, Abregelung, Aggregate, die diese Tage enthalten). Erlaubt: Wetter des ganzen
   Jahres, Kapazitäten, veröffentlichte Grenzen, Tarifregeln. Brennstoff- und CO2-Preise nur so, wie sie
   **vor** der Auktion bekannt waren (Regel B2). Jedes Abrufskript für Marktdaten sperrt September 2025.
3. **Keine Zahl erfinden.** Jede Zahl hat eine Quelle (URL oder Dokument mit Seite/Tabelle) und ein
   Abrufdatum. Ohne Quelle: `value` leer, `status = not_found`, in NOTES.md, was versucht wurde.
4. **Nicht an den Trainingswerten ausrichten.** Kein Parameter wird nach den Scores gewählt oder
   nachgestellt. Liefern Quellen eine Spanne, gilt deren Mitte. Ein Schritt wird **nicht** zurückgenommen,
   weil sein Score schlechter ist. Er bekommt seine Zeile in der Punktetabelle, und die Diagnose zeigt, ob
   er realistischer ist.
5. **Zurückgenommen wird nur bei technischem Versagen:** Lösung bricht ab, unzulässig, Lastabwurf steigt
   über 1 GWh pro Woche über den Stand davor, oder `backcast_all` scheitert. Dann `git checkout` der
   geänderten Dateien auf den letzten Commit, Ursache in NOTES.md, weiter mit dem nächsten Schritt.
6. **Ein Modellschritt = eine Änderung:** umsetzen, `pixi run snakemake backcast_all -c4 --configfile
   config/config.backcast.yaml`, Diagnose in den eigenen Ordner (B0), eine Zeile in der Punktetabelle in
   `workshop/plan/README.md`, NOTES.md, ein Commit.
7. **Datenquellen:** Rohdaten in `raw/` (git-ignoriert), Skripte daneben, Auswertung mit `pixi run python
   -I <skript> <pfade>`.
8. **Git:** nur eigene Dateien mit `git add <pfade>`. Vor jedem Push `git pull --rebase --autostash`.
   Nie force-pushen.
9. **Grafiken** im Workshop-Stil (`.claude/skills/plot-style/SKILL.md`, `workshop/plotstyle/`), PNG 300 dpi + PDF.
10. **Parameter-CSV-Schema** für alle gesammelten Werte: `group, item, quantity, value, low, high, unit,
    season, source, retrieved, status` (`ok`, `range`, `derived`, `not_found`).

## Vorbedingung für Phase B (prüfen, nicht fragen)

`git status` darf in `workshop/calibration.py`, `config/`, `rules/`, `scripts/` und
`workshop/interchange/2026-12-11_diagnostics/*.py` **keine fremden, nicht committeten Änderungen**
zeigen (das wäre jemand anderes, der gerade daran arbeitet). Sonst: Phase A vollständig ausführen,
Phase B auslassen und im Schlussbericht vermerken. Dasselbe, wenn `diagnostics.py` keinen Zielordner als
Argument annimmt (`diagnostics.py <ordner>`).

## Phase A – Daten (keine Modelländerung)

Ordner: `workshop/interchange/2026-12-11_heat-demand/`, `…_ntc/`, `…_res-marketing/`, `…_plant-costs/`.

**A1 Brennstoff- und CO2-Preise** (`…_plant-costs/fuel_prices_2025.csv`: `month, carrier, eur_per_mwh_th,
source, status`; Monate Dez. 2024 bis Dez. 2025):
- Erdgas: World Bank Commodity Price Data (Pink Sheet, monatlich) „Natural gas, Europe“ in USD/MMBtu →
  EUR/MWh_th (Kurs: EZB-Referenzkurs Monatsmittel; 1 MMBtu = 0,29307 MWh).
- Steinkohle: World Bank „Coal, South African“ USD/t → EUR/MWh_th (Heizwert 25,1 GJ/t = 6,97 MWh/t).
  Ersatz: „Coal, Australian“.
- CO2: EUA-Monatsmittel aus einer öffentlichen Quelle (z. B. Ember Carbon Price Viewer, Instrat). Ersatz:
  74 EUR/t konstant (Wert der Baseline), `status = derived`.
- Braunkohle: variable Brennstoffkosten aus Literatur/Studien zum deutschen Strommarkt (Spanne, Mitte).
  Ersatz: 7,94 EUR/MWh_th der Kostendatenbank, `status = derived`.
- Öl: World Bank „Crude oil, Brent“ → EUR/MWh_th. Biomasse bleibt beim Wert der Kostendatenbank.

**A2 Wärmeindex** (`…_heat-demand/`, Ergebnis `workshop/heat_index_2025.csv`: `time_utc, temperature_c,
heat_index`, 8760 Zeilen):
- Open-Meteo Historical API (`archive-api.open-meteo.com`, kein Schlüssel), `temperature_2m`, stündlich,
  UTC, 2025. Ersatz: DWD CDC Stationsdaten. Städte (Gewicht Mio. Einwohner): Berlin 3.7, Hamburg 1.9,
  München 1.5, Köln 1.1, Frankfurt 0.77, Stuttgart 0.63, Düsseldorf 0.63, Leipzig 0.62, Dortmund 0.59,
  Essen 0.58, Hannover 0.55, Nürnberg 0.53.
- Tagesmittel geglättet mit Gewichten 1, 0.5, 0.25, 0.125 (normiert); `h = max(0, 15 − T)`; Tagesform aus
  `data/heat_load_profile_BDEW.csv` (Spalten `residential space weekday/weekend`); Warmwasser-Grundlast
  15 % des Winter-Spitzenwerts; Normierung auf 0..1 über das Jahr.

**A3 Kraftwerksparameter** (`…_heat-demand/plant_parameters.csv`, Schema Regel 10):
- KWK-Anteil der Leistung je Träger (Braunkohle, Steinkohle, Erdgas, Biomasse, Abfall): BNetzA
  Kraftwerksliste → AGEB/Destatis → Ersatz `Set == 'CHP'` aus `powerplants.csv` mit `status = derived`
  und dem Vermerk, dass dieses Flag überschätzt.
- Mindestlast je Träger (Literatur); Ersatz: `data/unit_commitment.csv`, `status = derived`.
- Saisonale Verfügbarkeit je Träger (Winter, Sommer) aus Literatur; Ersatz: `not_found`.
- Biomasse-Volllaststunden 2024 (AGEB oder Energy-Charts Jahreswerte).

**A4 Handelskapazitäten** (`…_ntc/ntc_seasonal.csv`: `border, direction, season, mw, low, high, method,
source, retrieved, status`): Grenzen AT, BE, CH, CZ, DK, FR, LU, NL, PL, beide Richtungen.
Quellen: (1) ENTSO-E Transparency „Forecasted Transfer Capacities“, nur ohne Schlüssel; (2) ÜNB-
Veröffentlichungen; (3) JAO Publication Tool (Core-Grenzen: Median der Monate der Saison); (4) ENTSO-E/
ACER-Berichte. Saisons: Winter Okt.–März, Sommer Apr.–Sep., für Sommer nur Apr.–Aug. 2025 verwenden.
Dazu `ntc_vs_model.csv` mit `s_max_pu = 0.7 · min(1, NTC_min / Modell)` je Grenze und Saison
(`NTC_min` = kleinere Richtung; Modellkapazität GW: CH 14.0, NL 9.5, AT 7.0, DK 5.6, PL 4.9, CZ 4.8,
FR 4.4, LU 2.8, BE 1.0).

**A5 Vermarktung der Erneuerbaren** (`…_res-marketing/res_marketing.csv`): Anteil feste Vergütung vs.
Direktvermarktung je Technologie; mittlere Marktprämie 2025 (Marktwerte ohne September) als Spanne;
Solarspitzengesetz; Redispatch 2.0 Mindestfaktor (EE 10) und typische Kosten konventionellen
Redispatchs → `C_REDISP`.

Je Ordner NOTES.md (Frage, was getan, Ergebnis, Entscheidungen, Lücken, Dateien), ein Commit je Ordner.

## Phase B – Modellschritte (Reihenfolge fest)

**B0 Diagnose nach jedem Schritt:** `pixi run python workshop/interchange/2026-12-11_diagnostics/
diagnostics.py <schrittordner>` und `report.py <schrittordner>`. **Nie** ohne Zielordner aufrufen, sonst
wird der Baseline-Bericht von M1 überschrieben. In NOTES.md: Scores vorher/nachher, Abregelung nach
Technologie, Erzeugung je Preisband, Lastabwurf.

Alle Konstanten stehen oben in `workshop/calibration.py` mit Quelle im Kommentar; jede Änderung als
eigene Funktion, aufgerufen in `calibrate()`. Bestehende Funktionen (M2) bleiben unverändert.

| Schritt | Änderung (fest entschieden) | Ersatzregel |
|---|---|---|
| **B1 M3b** | Netzlauf: deutsche Solar-Generatoren `marginal_cost = −1000` (letztes Mittel). Marktlauf unverändert. | Bei numerischen Problemen −200. |
| **B2 M4.1 Preise** | `marginal_cost` aller thermischen Generatoren (alle Länder) neu: `fuel/eff + VOM + CO2 · intensity/eff`, VOM und Intensität aus `resources/de-backcast-2025/costs_2025_processed.csv`, eigene Effizienz je Generator. **Preise des Vormonats** der Woche (Woche im Januar → Dezember-Werte; Testwoche → August-Werte); so ist jeder Wert vor der Auktion bekannt. | Fehlt ein Preis: Wert der Kostendatenbank. |
| **B3 M4.1 Kostenstufen** | Je deutschem Knoten: Braunkohle und Steinkohle in die Anlagen am Knoten aufteilen (`powerplants.csv`, Spalte `bus`, Anlagen ≥ 50 MW, Rest in eine Sammelanlage); Gas (GuD) bei ≥ 3 Anlagen am Knoten in 3 Wirkungsgrad-Klassen (Terzile). Summe `p_nom` je Knoten und Träger bleibt; Anteile proportional zur Anlagenleistung; eigene Effizienz und Kosten wie B2. | Ohne Anlagendaten am Knoten: Generator bleibt. |
| **B4 M5 Grenzen** | `s_max_pu` aller Leitungen einer deutschen Grenze = Wert aus `ntc_vs_model.csv` für die Saison der Woche (Okt.–März Winter, sonst Sommer); DC-Verbindung nach BE: `p_max_pu`, `p_min_pu` entsprechend. Beide Läufe. Innere Leitungen bleiben 0,7. | Grenze ohne Wert: bleibt 0,7. |
| **B5 M4 Verfügbarkeit** | Deutsche thermische Generatoren: `p_max_pu` × saisonale Verfügbarkeit (A3); Biomasse: `p_max_pu = Volllaststunden / 8760`. | Fehlender Wert: unverändert. |
| **B6 M4 KWK-Mindestbetrieb** | `p_min_pu(t) = KWK-Anteil × Mindestlast × heat_index(t)`, je Träger, höchstens `p_max_pu`; beide Läufe. | Fehlender KWK-Anteil: Schritt für diesen Träger auslassen. |
| **B7 M4 Braunkohle-Boden** | `p_min_pu = max(p_min_pu, Mindestlast_Braunkohle × p_max_pu)` für deutsche Braunkohle; als Übergang bis M6 markiert. | — |
| **B8 M3a** | Marktlauf und Netzlauf: deutsche Wind- und Solar-Generatoren in einen Teil fester Vergütung (`p_min_pu = p_max_pu`) und einen Teil Direktvermarktung (`marginal_cost = −Marktprämie`, Mitte der Spanne) aufteilen, nach Anteilen aus A5. Je deutschem Knoten eine „Abregelung als letztes Mittel“ (Generator mit `p_max_pu = 0`, `p_min_pu = −1`, `p_nom` = Wind+Solar am Knoten, `marginal_cost = −500`: bei Aufnahme (`p < 0`) kostet jede MWh 500 EUR, die Senke wirkt also erst bei einem Preis von −500 EUR/MWh). Solar-Regel aus B1 bleibt. | Fehlen Anteile oder Prämien: Schritt auslassen. |
| **B9 M3 3b Wind** | Netzlauf: deutsche Wind-Generatoren `marginal_cost = −C_REDISP` (A5). | Fehlt `C_REDISP`: auslassen. |

Prüfungen nach jedem Schritt (in NOTES.md, nicht als Stellschraube): Lastabwurf, Energiebilanz,
negative Preisstunden, Nutzung der Senke aus B8 (Energie je Woche).

## Abschluss

1. Punktetabelle in `workshop/plan/README.md` hat eine Zeile je ausgeführtem Schritt; Statusspalten der
   betroffenen Schritte aktualisiert (`done`, `teilweise`, `ausgelassen: Grund`).
2. Ein zusammenfassendes `workshop/interchange/<datum>_autonomous-run/NOTES.md`: Tabelle aller Schritte
   (ausgeführt / zurückgenommen / ausgelassen, Grund), Scores nach jedem Schritt, alle Entscheidungen,
   alle Lücken, was für M6 und M7 offen bleibt.
3. Commit, `git pull --rebase --autostash`, Push.
4. Schlussbericht im Chat mit denselben Punkten. Keine Rückfrage.

## Fertig, wenn
Phase A: vier Datenordner mit CSV (Quelle oder `not_found` je Zeile) und NOTES.md gepusht, Wärmeindex
mit 8760 Stunden. Phase B: jeder Schritt B1–B9 ausgeführt, zurückgenommen oder mit Grund ausgelassen;
jede ausgeführte Änderung mit Score-Zeile, Diagnose-Ordner und Commit; der M1-Baseline-Ordner unverändert.
