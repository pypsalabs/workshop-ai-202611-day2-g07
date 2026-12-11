# M6 – Unit commitment: MILP market run, commitment as lower bound in the grid run (fallback: linearized UC)

## Goal
The model price is too flat and never negative (June: 32 observed negative hours). Minimum stable load,
start-up costs and minimum up/down times create must-run, negative prices and evening peaks.

## Group decisions
- Market run: MILP unit commitment, then commitment fixed and LP re-solved to get prices.
- Grid run: MILP as well; the market commitment is a **lower bound**
  (`status_grid[g,t] ≥ status_market[g,t]`): units committed by the market stay on, the grid run
  may start more (as redispatch can).

## Already there
- All thermal units: `p_min_pu = 0`, start-up cost 0, min up/down 0, not committable; one unit per node
  and carrier (DE: CCGT 96, OCGT 100, coal 29, lignite 17, oil 100, biomass 100).
- UC parameters of PyPSA-Eur: `data/unit_commitment.csv` (p_min_pu OCGT 0.2, CCGT 0.45, coal 0.38,
  lignite 0.5, nuclear 0.5; min up 0/4/8/8/10 h; min down 0/2/8/8/10 h; start-up 24/60/49/49/250 EUR/MW;
  ramp limits).
- Solver settings in `config/config.backcast.yaml` are LP-only (barrier, crossover).

## Adaptations after M1 (2026-12-11)
- Run order: 5th, after M3. Baseline check: `p_min_pu` 0 everywhere, no UC attributes (M1 report §6).
- **Replaces the transitional lignite floor of M4 (4d):** remove it (or keep only its CHP part) when
  lignite becomes committable, to avoid double counting.
- If M4 4c split the thermal generators into efficiency classes, commit per class (less lumpy than one
  unit per node and carrier).
- Check in the M1 report: thermal output by price band rises gradually and stays above zero at low prices;
  evening peaks appear.

## Tasks
1. `calibrate()`: `committable=True` for lignite, coal, CCGT, nuclear (DE and neighbours); parameters read
   from `data/unit_commitment.csv`; `start_up_cost = EUR/MW × p_nom`. OCGT, oil, biomass stay LP.
2. Config: switch `backcast: unit_commitment: milp | linearized | none` (see fallback levels); add `MipGap` (~0.005) and `TimeLimit` to the
   COPT options.
3. `scripts/backcast/solve_week.py`, variant `market`: solve MILP → fix commitment
   (`p_max_pu ← status·p_max_pu`, `p_min_pu ← status·p_min_pu`, `committable=False`) → re-solve LP for
   prices. Store the MILP status in the exported network (`generators_t.status`).
4. `rules/backcast.smk`: for `variant == "grid"` add `solved_market.nc` of the same week as input
   (input function on the wildcard).
5. `solve_week.py`, variant `grid`: MILP with the same committable units, plus lower bound on
   `m.variables["Generator-status"]` from the market status (constraint or bound in the internal
   `extra_functionality`, independent of the group's hook). Assert generator names agree in both runs.
6. Heat-dependent CHP must-run is in M4; with UC, apply the M4 floor only to the committed CHP part, or use the higher of both.
7. Rerun `backcast_all` (use `-c2` if memory is tight), M1 diagnostics, score row, NOTES.md.

## Fallback levels (if the MILP is too slow, too large for 15 GB, or prices are unusable)
1. **Linearized unit commitment with start-up cost** (PyPSA `n.optimize(..., linearized_unit_commitment=True)`):
   status is continuous in [0, 1], start-up cost, `p_min_pu` and min up/down times enter the tight LP
   relaxation. It stays an LP: prices come directly from the solve, no fix-and-resolve step, ~25 s per solve.
   - Config switch `backcast: unit_commitment: milp | linearized | none`, read in `solve_week.py`
     and passed to `n.optimize`.
   - Grid run: same lower bound `status_grid ≥ status_market` on the continuous status.
   - Start-up costs then partly enter the price (the relaxation spreads them over the hours), which
     pushes evening peaks up; document this.
2. **No UC, floors only:** M4 heat-dependent must-run and a flat minimum-load floor for large units.
Compare levels on the training weeks with the M1 diagnostics; choose by realism and runtime, not by the
lower score alone.

## Done when
MIP gap within setting; fixed-LP prices without NaN; `status_grid ≥ status_market` in every hour
(report hours with extra commitment in the grid run); runtime and peak memory noted (limit 15 GB);
`backcast_test` still runs (predictions only, no observed September data). Committed, pushed.

## Caveats
Aggregated units (one per node and carrier) make binary commitment too lumpy; a later refinement is
integer commitment of `p_nom / block size` units. This step changes shared workflow files
(`solve_week.py`, `rules/backcast.smk`): tell the other group member before pushing.
