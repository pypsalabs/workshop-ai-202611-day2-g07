# M3 – How renewables bid in the market and how their curtailment is priced in redispatch

Run order: 4th, after M2, M4 and M5 (see README). **The solar part of 3b (no grid-caused solar
curtailment) is split off as `M3b_solar_redispatch.md` and may run early.** Inputs for 3a come from D3
(`D_sources_M4_M5_M3.md`).

## Goal
Two known errors of the baseline:
- The model never has negative prices (June: 32 observed hours), because wind and solar bid ~0 EUR/MWh
  and are curtailed freely in the market run, like a flexible plant.
- The grid run curtails 3× too much in June, in tall solar peaks: curtailing renewables is free there,
  while in reality TSOs curtail renewables last and at a high imputed cost.

## Options
### 3a – Market run: renewables are not a flexible plant
Split German wind and solar into bidding segments (in `calibrate()`, variant `market`; neighbours
optional, same logic):
1. **Must-take** (fixed feed-in tariff, small rooftop PV, plants without remote control): cannot be
   curtailed by the market. Implementation: a share `S_MUSTTAKE` of each generator gets
   `p_min_pu = p_max_pu` (split the generator into a must-take and a flexible part with
   `p_nom × share`).
2. **Direct marketing** (market premium): bids at the negative of its premium, curtailed when the price
   falls below it. Implementation: `marginal_cost = −PREMIUM` (EUR/MWh, per technology, e.g. onshore
   −20 … −60, solar −10 … −40; since the 2025 "Solarspitzengesetz" new plants get no premium at negative
   prices, i.e. bid ~0).
3. **Feasibility:** with must-take, supply can exceed demand + export + storage. Add one "market
   curtailment of last resort" per bus at the market floor price (−500 EUR/MWh) so every hour solves
   and the price can go negative instead of infeasible.
- Shares and premiums from published statistics (BNetzA/Netztransparenz EEG data: capacity in fixed
  tariff vs direct marketing; average market premiums 2025), **not** fitted to observed prices.
- Consistency: the grid run must use the same segments, otherwise "grid minus market" curtailment
  measures a difference in bidding instead of the grid.

### 3b – Grid run: curtailment of renewables is expensive in redispatch
In Germany (Redispatch 2.0, §13 EnWG) renewables are curtailed only if this relieves the congestion
substantially more than conventional redispatch: BNetzA set an imputed price with a **minimum factor
of 10** for renewables (5 for CHP).
- Implementation (variant `grid`): curtailing renewables costs `C_REDISP` per MWh in addition. Either
  (i) lower the renewable `marginal_cost` to `−C_REDISP` in the grid run only, or (ii) cleaner: grid
  run = redispatch relative to the market dispatch (keep the market dispatch as reference, cost on
  up/down deviations, renewable downward deviation × factor). Start with (i); (ii) is the fallback if
  (i) distorts the merit order.
- `C_REDISP` from the factor of 10 × a typical conventional redispatch cost, documented.
- Note: the grid run's prices are not scored, so a cost there only changes *which* unit is redispatched,
  not the scored price.

## Adaptations after M1 (2026-12-11)
**Group decision (2026-12-11, after M1): no solar curtailment by the grid.** TSO-ordered curtailment
(the observed series) hits wind; solar sits mostly in distribution grids, and DSO curtailment is not in
the observed data. M1 agrees: observed June curtailment follows the wind, no midday peaks, while the model
curtails 204 GWh of solar. The scored definition (`compute_metrics.py`, solar in `curtailment_carriers`)
stays unchanged; the *model* must stop producing grid-caused solar curtailment.
- **Implementation in 3b (variant `grid` only):** solar gets a much more negative `marginal_cost` than
  wind (curtailing solar is the very last resort in redispatch), e.g. `C_SOLAR` well above `C_REDISP`.
  The surplus the market sheds as solar is then shed as wind in the grid run; the scored difference is
  clipped once over all carriers, so it still counts only grid-caused curtailment. Check in the M1 report:
  solar share of grid-caused curtailment ≈ 0, total not inflated.
- If 3a makes solar must-take in both runs, keep the grid-run solar cost anyway (consistency).
- **Order: M5 runs before M3** (adopted 2026-12-11). In the June market run Germany
  exports up to 34.8 GW at midday (observed max 15.1 GW): neighbours absorb the surplus at ~0 EUR/MWh, so
  negative bids (3a) would mostly raise exports instead of lowering the price. Judging 3a on that model
  invites larger shares or premiums than the sources support (tuning one step to compensate another).
  Transfer capacity is an input (published NTC), and the plan's rule is inputs first, market rules next.

## Tasks
1. Collect shares and premiums with sources (allowed data, any week); constants at the top of
   `calibration.py`.
2. 3a, rerun `backcast_all` and M1 diagnostics, score row. Check negative-price hours and that the last
   resort is rarely used (report its energy).
3. 3b, rerun, score row. Check that June curtailment drops and shifts from solar to wind.
4. NOTES.md in `workshop/interchange/<date>_renewable-dispatch/`; commit, push.

## Done when
Negative prices appear where surplus is real; last-resort use reported; curtailment by technology in
the M1 plot is plausible; scores recorded.

## Interactions
M6 (unit commitment) also produces negative prices through must-run; tune neither against the other's
effect. M4 must-run floors add to the surplus that 3a turns into negative prices.
