# Final results of the AUTO run (state B3 classes, 2026-12-11)

Model state: M2.1/M2.3 wind, C1, C2 (redispatch), B2 running costs, B4 NTC (market run), B2a waste
must-run, B3 cost steps "classes" (`workshop/calibration.py`, `STEPS`). Copied from
`results/de-backcast-2025/backcast/` after the final `backcast_all backcast_test` run (14:30 UTC).

- `2025-01-06/`, `2025-06-23/`: training weeks – `predictions.csv`, `metrics.csv`, `comparison.png`.
- `2025-09-15/`: test week – model predictions only (no observed data; scores empty),
  `submission_2025-09-15.csv` = `workshop/submission/2025-09-15.csv` (hand-in).
- `metrics_summary.csv`: scores of both training weeks.

Training: price MAE 24.2 / 19.9 EUR/MWh, curtailment MAE 18.1 / 58.0 GWh/d (Jan / Jun).
Test week: mean price 34.9 EUR/MWh, curtailment 647 GWh. Report: `../BERICHT.md`;
presentation: `../bericht/praesentation_B4.pptx` (state B4; final numbers in the report addendum).
