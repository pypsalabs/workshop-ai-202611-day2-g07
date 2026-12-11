# M3b – No grid-caused solar curtailment (reduced part of M3, can run early)

Run order: a small model change that does not depend on M4 or M5, so it may run right after M2 or after
M4.1 (one change at a time, own score row). The rest of M3 (must-take shares, negative bids) stays after
M5.

## Why now
Group decision 2026-12-11: TSO-ordered curtailment (the observed, scored series) hits wind; solar sits in
distribution grids and is curtailed by DSOs, which the observed data does not contain. After M2 the model
still curtails **164 of 352 GWh as solar in June** (grid minus market), in midday peaks. This is a
structural reason that holds for any week, not a fit. The scored definition (`compute_metrics.py`, solar
in `curtailment_carriers`) stays unchanged; the model must stop producing it.

## Facts (checked 2026-12-11)
- German solar: carrier `solar` 109.5 GW (`solar-hsat` 0 GW), `marginal_cost` 0.010 EUR/MWh; onwind and
  offwind 0.015.
- Scored curtailment = (grid-run curtailment − market-run curtailment) summed over all VRE carriers,
  clipped at 0 per hour. If the grid run sheds wind instead of solar for the same surplus, the
  difference stays the same; only grid-caused solar curtailment disappears.

## Tasks
1. In `calibrate()`, variant `grid` only: give German solar a strongly negative `marginal_cost`
   (`C_SOLAR_REDISPATCH`, e.g. −1000 EUR/MWh, documented as "last resort": far below every other cost
   in the model, so the grid run curtails solar only when nothing else helps). Wind keeps its cost
   for now (M3 3b sets the wind redispatch cost later). Market run unchanged.
2. Check that no hour becomes infeasible and that load shedding does not rise.
3. Run `backcast_all`; diagnostics into `workshop/interchange/<date>_solar-redispatch/`
   (`diagnostics.py <folder>`, `report.py <folder>`); score row; NOTES.md; commit, push.

## Done when
- Grid-caused solar curtailment ≈ 0 in both weeks (M1-style curtailment figure by technology).
- Total grid-caused curtailment does not grow beyond the shift to wind (report both numbers).
- The market-run price is unchanged (the change touches the grid run only); check `price_mae` equal.

## Caveats
The grid run's prices are not scored, so a large negative cost there only changes which unit is
redispatched. If the solve becomes numerically unstable with −1000, use the smallest value that still
puts solar last (state it).
