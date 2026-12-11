# D2-kurz Wind fleet parameters and loss factors

**Question.** Fleet hub height, rated wind speed and specific power of the German offshore and
onshore fleet, plus literature loss factors (offshore availability, electrical, wake; onshore
availability) for M2c S1a, S1c, S1e.

**Done.** Read the WindGuard offshore status 2024 (existing copy in `../../2026-12-11_wind-fit/raw/`),
downloaded the WindGuard onshore status 2024 (one further source), NREL/TP-6A40-91900 (offshore
losses) and UBA 2013 (onshore availability). `build_fleet_parameters.py` writes the CSV and asserts
that every sourced number appears verbatim in the `pdftotext` output. Retrieved 2026-12-11.
No Global Wind Atlas, no forecasts per control area.

**Result.** Offshore fleet (31.12.2024, 9,222 MW, 1,639 turbines): mean hub height 96 m, rotor 136 m,
5.63 MW, specific power 378 W/m² (WindGuard p. 7, per-turbine means). Onshore fleet values are
not in the report (only the 2024 new build: 143 m hub, 302 W/m²; fleet mean rating 2.21 MW derived).
Loss factors: offshore availability 0.927 (0.868-0.985), electrical 0.965, wake 0.868 (0.78-0.956)
(NREL, US sites); onshore availability 0.97 (UBA). Product offshore at midpoints ~0.78, well below
the flat 0.8855 in PyPSA-Eur.

**Assumptions.**
- Offshore WindGuard averages are per-turbine means (9,222 MW / 1,639 = 5,627 kW), not capacity-weighted;
  a capacity-weighted hub height would be somewhat higher (newer, larger turbines). Used as fleet value.
- Rated wind speed has no source; a generic value is derived from the specific power,
  `v_r = (2 SP / (rho Cp_r))^(1/3)`, rho = 1.225 kg/m³, Cp at rated 0.30-0.45 (assumption) ->
  offshore 11.9 m/s (11.1-12.7). Status `derived`.
- NREL offshore loss ranges come from US sites (min-max over sites); `value` = midpoint of min-max as the
  schema requires (medians: availability 0.944, wake 0.884). Wake = internal wakes only.
- Onshore 2024 new-build values are upper (hub) / lower (specific power) bounds for the fleet, not fleet values.
- UBA availability 3 % is a yield deduction from a 2013 study (energetic, not time-based availability).

**not_found.** offshore capacity-weighted hub height; offshore rated wind speed (sourced); onshore
fleet hub height, fleet specific power, fleet rated wind speed (would need MaStR, outside D2-kurz).

**Files.** `build_fleet_parameters.py`, `fleet_parameters.csv`, `raw/` (PDFs and text extracts; git-ignored).
Rerun: `pixi run python -I workshop/interchange/2026-12-11_wind-timeseries/data_fleet/build_fleet_parameters.py workshop/interchange/2026-12-11_wind-timeseries/data_fleet/raw workshop/interchange/2026-12-11_wind-timeseries/data_fleet/fleet_parameters.csv`
(raw text files: `pdftotext -layout` of the four PDFs; offshore.txt from the wind-fit copy).
