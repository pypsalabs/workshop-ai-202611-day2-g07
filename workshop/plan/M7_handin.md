# M7 – Final scores and hand-in

## Goal
Freeze the model, document what was changed and why, and hand in the test-week predictions.

## Tasks
1. Rerun `backcast_all` with the final `calibration.py` / configs; final row in the score table
   (`workshop/plan/README.md`); M1 diagnostics of the final model.
2. Review every change of M2 to M6 for overfitting to the training weeks; list in `workshop/plan/README.md`
   which parameters came from sources and which were fitted to training data (M2 wind fit).
3. Test week: `pixi run snakemake backcast_test -c4 --configfile config/config.backcast.yaml`
   (plus the group's config files after it) → `workshop/submission/2025-09-15.csv` (168 h, UTC,
   `price_eur_mwh`, `curtailment_mw`). Check: 168 rows, no NaN, no load shedding.
4. Never fetch or open observed data of 15 to 21 September 2025. Pre-auction data (forecasts, capacities,
   outages, trade limits) used by M2 to M6 for the test week (announced outages, trade limits, temperature) is allowed.
5. Commit and push the submission with the names of the group (`git pull --rebase` first).
