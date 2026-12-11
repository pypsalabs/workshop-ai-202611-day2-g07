# B1 (M3b): keine netzbedingte Solarabregelung im Netzlauf

**Frage.** Das Modell regelt im Netzlauf Solar ab, obwohl die beobachtete Reihe nur die von den
Übertragungsnetzbetreibern angeordnete Abregelung enthält. Diese betrifft Wind; Solar wird von
Verteilnetzbetreibern abgeregelt, und für deren Netz hat das Modell keine Darstellung. Was ändert sich,
wenn deutsche Solaranlagen im Netzlauf nur als letztes Mittel abgeregelt werden?

**Was geändert wurde.** In `workshop/calibration.py` kam die neue Funktion `protect_solar_in_grid_run(n, variant)`
hinzu (Commit 8a53790, `git show 8a53790 -- workshop/calibration.py`). Sie wird in `calibrate()` nach
`apply_wind_curves` aufgerufen. Nur für `variant == "grid"` setzt sie `marginal_cost =
SOLAR_GRID_MARGINAL_COST = -1000.0` EUR/MWh für alle Generatoren an deutschen Bussen, deren Träger mit
`solar` beginnt. Etwaige zeitabhängige `marginal_cost`-Spalten dieser Generatoren entfernt sie. Der
Marktlauf bleibt unverändert, der Preis also auch. Den Ersatzwert −200 bei numerischen Problemen
(Auftrag B1) brauchte es nicht: Beide Wochen wurden gelöst, siehe `diag/`.

**Ergebnis.** Die Solarabregelung im Netzlauf fällt im Juni von 174.94 auf 0 GWh, im Januar von 4.39 auf
0 GWh. Das Netz regelt stattdessen mehr Wind ab: im Juni onshore 145.41 → 218.78 GWh und offshore
61.56 → 90.58 GWh. Preis, negative Preisstunden und Lastabwurf bleiben gleich.

## Kennzahlen der Trainingswochen (vorher = M2.3, nachher = B1)

Abregelung je Technologie in GWh/Woche: Spalten `curt_grid_*`/`curt_market_*` aus `step_summary.py`.
„Vorher“ stammt aus `workshop/interchange/2026-12-11_wind-calibration/diag_3_year_seasonal/`
(nachgerechnet mit `step_summary.py … /tmp/x.csv`), „nachher“ aus `B1_M3b/summary.csv`. Die Scores für
„vorher“ stehen in `diag_3_year_seasonal/report/scores.csv`, die für „nachher“ in
`B1_M3b/diag/report/scores.csv` (= `summary.csv`). `step_summary.py` liest die Scores immer aus dem
aktuellen `results/…/metrics.csv` und taugt deshalb nur für die Abregelungsspalten eines alten
Diagnoseordners.

| Größe | Jan vorher | Jan nachher | Jun vorher | Jun nachher |
|---|---|---|---|---|
| Abregelung Netz, Onshore-Wind | 10.45 | 11.96 | 145.41 | 218.78 |
| Abregelung Netz, Offshore-Wind | 0.73 | 1.13 | 61.56 | 90.58 |
| Abregelung Netz, Solar | 4.39 | 0.0 | 174.94 | 0.0 |
| Abregelung Markt, Onshore / Offshore / Solar | 0 / 0 / 0 | 0 / 0 / 0 | 8.91 / 3.08 / 0 | 9.74 / 2.35 / 0 |
| Abregelung gewertet (beobachtet) | 15.57 (321.91) | 13.09 (321.91) | 380.22 (230.06) | 309.35 (230.06) |
| Preis-MAE EUR/MWh | 25.64 | 25.64 | 19.63 | 19.63 |
| Abregelung, täglicher MAE GWh/d | 43.76 | 44.12 | 29.79 | 23.13 |
| Abregelung, tägliche Korrelation | 0.50 | 0.62 | 0.28 | 0.47 |
| Negative Preisstunden Modell (beobachtet) | 0 (0) | 0 (0) | 0 (32) | 0 (32) |

Die Trainingsscores sind nur berichtet. Sie haben nichts entschieden (Auftrag 0.4). B1 ist ein
entschiedener Schritt (Gruppenentscheidung nach M1, Auftrag Phase B).

**Validierung.** Für B1 wurden die Validierungswochen nicht gelöst. Nach Auftrag 0f geschieht das nur
beim Start, bei den Alternativen in B3/B6, nach B9 und nach der Wind-Übernahme. Der Ausgangsstand ist
in `../validation/00_start_daily_weeks.csv` festgehalten (Score-Tabelle: 21.8 EUR/MWh, täglicher MAE).

## Prüfungen (Diagnose `diag/`)

- **Lastabwurf:** laut `results/de-backcast-2025/backcast/weeks/<woche>/metrics.csv` im Januar 604.79 MWh in
  beiden Läufen und im Juni 0. Laut Score-Tabelle in `workshop/plan/README.md` ist das unverändert
  gegenüber M2.3. `compute_metrics.py` zählt alle Lastabwurf-Generatoren des Netzes; in
  `diag/summary.csv` steht für Deutschland 0.0 GWh, der Lastabwurf liegt also außerhalb Deutschlands.
- **Energiebilanz:** Die Prüfwerte von `diagnostics.py` werden nur ausgegeben, nicht gespeichert. Aus
  `diag/<woche>/diagnostics_<woche>.csv` nachgerechnet (Summe `gen_<lauf>_*` − `load_model`) ergibt sich
  höchstens 0.02 MW je Lauf und Woche; das ist die Rundung der CSV auf 0.01.
- **Preis = predictions.csv:** max |`price_model` (diag) − `predictions.csv`| = 0.005 EUR/MWh (Rundung).
- **Abregelung je Technologie = metrics.csv:** Januar 12.0 + 1.1 + 0.0 = 13.1 GWh gegen
  `curtailment_model_gwh` 13.086; Juni 218.8 + 90.6 + 0.0 = 309.4 GWh gegen 309.35 (`diag/summary.csv`,
  `diag/report/scores.csv`).
- **Negative Preisstunden im Netzlauf (DE):** 0 in beiden Wochen (`price_grid_run_DE` in den diag-CSVs).

## Entscheidungen
- B1 nach Auftrag, Phase B, ohne Alternativen. Umsetzung im Netzlauf für alle deutschen Träger, die mit
  `solar` beginnen (Register A095).

## Annahmen
- A095 (O3): Solar −1000 EUR/MWh nur im Netzlauf, alle DE-Träger `solar*`, Marktlauf unverändert.
- A002: B1 läuft mit dem Wind von M2.3.

## Dateien
- `summary.csv`: Kennzahlen nachher (aus `../step_summary.py`)
- `diag/2025-01-06/`, `diag/2025-06-23/`: `prices`, `curtailment`, `mix`, `inputs`, `borders_*` (png/pdf),
  `diagnostics_<woche>.csv`
- `diag/report/`: `scores.csv`, `price_response.csv`, `curtailment_split`, `dispatch_gap`, `border_gap`,
  `inputs_gap`, `price_response` (png/pdf)
- `diag/summary.csv`: Erzeugung, Abregelung, Last, Verfügbarkeit, Nettoimporte je Woche (GWh)
- Abbildung zur Wirkung: `diag/report/curtailment_split.png`, `diag/2025-06-23/curtailment.png`
