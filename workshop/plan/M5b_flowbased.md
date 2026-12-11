# M5b – Flow-based market coupling: a third model with a zonal PTDF built from the market results

Run order: after M5 (NTC per border), before M3 rest (README). Status: **idea, planned** 2026-12-11
(group input). Changes the shared workflow (`scripts/backcast/solve_week.py`, `rules/backcast.smk`, a new
rule), so tell the other group member before starting, as for M6. Not part of the autonomous task.

## Why

Since 2022 the day-ahead market of the Core region (DE-LU, FR, NL, BE, AT, CZ, PL and others) is cleared
with **flow-based market coupling (FBMC)**: trade between zones is limited not per border (NTC) but by
the physical flows that the zonal net positions cause on critical network elements. Today's model has
neither: the market run keeps the physical lines to and between the neighbours (a nodal model outside
DE-LU), and M5 will replace that by seasonal NTC. Both get the exports wrong in the hours that matter
(M1: Germany exports up to 34.8 GW at midday in June against 15.1 GW observed), which also hides the
negative prices that M3 is meant to produce.

**Idea (group, 2026-12-11):** build a **third model**, a flow-based market model with **bidding-zone
resolution**, next to `market` and `grid`. Its zonal PTDF is derived from the model itself: the market
results give the injection pattern inside each zone (generation shift keys), and the nodal PTDF of the
aggregated network gives the effect of each injection on the line flows. Zonal PTDF = nodal PTDF ×
GSK. The market model logic stays (zones as copper plates, one price per zone), only the cross-zonal
limits become flow-based.

## The method in short

For every week and hour `t`:

1. **Base case (D-2 forecast in reality).** Run today's market model with NTC limits (M5), stored as
   `solved_ntc.nc`. Put its nodal dispatch onto the full aggregated network and compute the DC load
   flow: reference flows `F_ref[l,t]` and reference net positions `NP_ref[z,t]`.
2. **Nodal PTDF** of the aggregated network (125 buses, 221 lines): `PTDF_n[l,b]` from the line
   reactances (`n.sub_networks…calculate_PTDF()`), slack in DE. HVDC links (BE–DE, DK–DE, DK–NL) enter
   as controllable injections at both ends (option F7).
3. **Generation shift keys from the market results.** `GSK[b,z,t]` = share of node `b` in the change of
   zone `z`'s injection, from the base-case dispatch (options F1).
4. **Zonal PTDF:** `PTDF_z[l,z,t] = Σ_b PTDF_n[l,b] · GSK[b,z,t]`. It changes per hour, because the GSK
   follow the market result.
5. **Critical elements (CNEC):** cross-border lines, plus internal lines whose maximum zone-to-zone
   PTDF is at least 5 % (the Core selection rule; options F3).
6. **Remaining available margin:** flow at zero net positions `F0 = F_ref − PTDF_z · NP_ref`;
   `RAM[l,t] = Fmax[l]·(1 − FRM) − F0[l,t]`, at least `minRAM · Fmax[l]` (70 % rule of the EU electricity
   regulation for cross-zonal trade, or the German action-plan value for 2025; options F4).
7. **Flow-based market model (`flowbased` variant):** every Core zone merged to one copper-plate bus
   (as `merge_price_zone` does for DE-LU today); CH and DK outside Core keep NTC (from M5). Constraints
   in `extra_functionality`, per CNEC and hour, both directions:
   `−RAM⁻[l,t] ≤ Σ_z PTDF_z[l,z,t] · NP[z,t] ≤ RAM⁺[l,t]`, with `NP[z,t]` the net position (generation −
   load − storage charging of zone `z`). Price = marginal price of the DE-LU bus, as today.

Steps 1–6 go into a new rule `build_flowbased_domain` (inputs: `solved_ntc.nc` and the week network;
output `weeks/<monday>/flowbased_domain.nc` with `PTDF_z`, `RAM⁺`, `RAM⁻`, CNEC list, GSK); step 7 is
the new variant.

## Two stages

1. **Third model, for comparison only.** Variant `flowbased` next to `market` and `grid`; nothing that
   is scored changes. Its own evaluation script compares prices and net positions with the NTC market
   run on the four validation weeks (March, May, August, October 2025; `D_auftrag_autonom.md`, 0d).
2. **Adoption (group decision after stage 1).** A config switch `backcast: market_coupling: ntc |
   flowbased` makes the `market` variant itself flow-based (two passes: NTC base case, then FB). The
   scored quantities stay defined as in `compute_metrics.py` (price = DE-LU price of the market run;
   curtailment = grid − market), only the market model behind them changes. The NTC run remains the
   base case.

## Options, tested in this order

Each option starts from the last accepted state. Decided by the validation-week rule (0d of the
autonomous task: daily price MAE over 28 validation days, paired; first option in the order that is not
significantly worse than the best; on a tie the simpler one). Training scores are recorded, never used.
Physical plausibility first: a domain in which the base case itself is infeasible is rejected.

| # | Option | Alternatives in order |
|---|---|---|
| F1 | GSK | (1) dispatchable generation of the base case (thermal, hydro, storage) per node, (2) all generation, (3) proportional to load |
| F2 | Base case | (1) NTC market result + DC load flow, (2) dispatch of the grid run |
| F3 | CNEC selection | (1) cross-border lines only, (2) plus internal lines with zone-to-zone PTDF ≥ 5 % |
| F4 | minRAM | (1) 70 % of `Fmax` (EU rule), (2) German action-plan value 2025 (sourced, D9), (3) no minimum |
| F5 | Iteration | (1) one pass, (2) base case updated with the FB result, at most 3 passes, stop when NP changes < 100 MW |
| F6 | FRM | (1) 10 % (common Core value), (2) sourced value per TSO (D9) |
| F7 | HVDC | (1) NTC links as today, (2) evolved flow-based: the DC flow as a variable with its own PTDF column (ALEGrO BE–DE) |
| F8 | Published domain (alternative) | the JAO Core publication (PTDF per zone, RAM per CNEC) directly as constraints on the model's net positions; zones not in the model at their published reference net position. Kept only if it beats the model-derived domain by the rule |

## Data (D9, can be collected in parallel, e.g. by the autonomous task's data agents)

- Core zone list 2025, CNEC selection threshold (5 %), FRM practice, minRAM: EU rule and the German
  action plan (BNetzA, ACER monitoring reports), all published.
- JAO Publication Tool, Core day-ahead: published PTDFs, RAMs and reference net positions per hour
  (published **before** the auction, so allowed for any week including the test week). For validation
  of the derived domain (training and validation weeks) and for option F8.
- Observed net positions and prices (Energy-Charts, JAO results) only for **validation weeks**, never
  September, never used to fit a parameter.

## Checks

- Zonal PTDFs: rows sum to zero over zones with slack handling; signs plausible (DE→FR raises the flow on
  DE–FR lines); comparison with JAO PTDFs of the same hours (correlation per CNEC type).
- Base case inside its own domain (feasibility); RAM never below minRAM.
- Flow-based result: DE net position and price vs the NTC run and vs the validation weeks; the
  M1-style border figure per neighbour.
- Energy balance per zone closes; load shedding not higher than in the NTC run.

## Done when

Stage 1: `flowbased` variant runs for training and validation weeks; options F1–F7 each decided by the
rule (F8 reported); evaluation table and figures in `workshop/interchange/<date>_flowbased/`; NOTES.md
with every assumption; committed and pushed. Stage 2 only after a group decision, with its own score row.

## Caveats

- The neighbours have only 1–4 nodes each, so their internal CNECs are coarse; loop flows through
  countries outside the model (SK, HU, SI, IT, …) are missing.
- The base case comes from the model's own NTC run, not from the TSOs' D-2 forecast; its errors enter
  the domain.
- More computation: one extra solve and one domain build per week (small: PTDF 221 × 125).
- If F8 is used for the test week, only the published pre-auction domain is allowed, no observed net
  positions or flows of 15–21 September.
