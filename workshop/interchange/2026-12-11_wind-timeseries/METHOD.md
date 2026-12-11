# Methodenblatt M2c – Wind aus der Wetter-Zeitreihe (Strang W, Optionen S0–S8)

Festgelegt 2026-12-11 vom Methoden-Subagenten, **bevor** ein Ergebnis berechnet ist (Auftrag 0.5).
Grundlage: `AGENTS.md`, `workshop/plan/M2c_wind_timeseries.md` (im Folgenden „M2c“),
`workshop/plan/D_auftrag_autonom.md` (Abschnitte 0, 0d, 0f, Phase A inkl. S8), Bestand in
`workshop/interchange/2026-12-11_wind-calibration/` (NOTES.md, `fit_wind.py`, `cv_timeseries.py`),
`workshop/wind_fit.yaml`, `workshop/wind_calibration.csv`, `workshop/calibration.py`.
Danach ändert sich diese Methode nur bei einem Fehler (neu festlegen, Grund ins Register).

Platzhalter in `‹spitzen Klammern›` werden aus den Dateien von D1 (`data_weather/`) und D2
(`data_fleet/`) gefüllt; für jeden steht unten eine Ersatzregel, falls D2 `not_found` meldet.

---

## 1. Ziel, Zielreihe, Stichprobe

- **Ziel:** stündliche Verfügbarkeit (vor Abregelung) der deutschen Wind-Generatoren aus der
  Wetter-Zeitreihe, je Technologie (offshore zuerst, onshore danach), so dass der **stündliche Fehler
  außerhalb der Stichprobe** sinkt. Kein Trainingsscore, keine Abregelung, kein beobachteter Wert der
  Testwoche entscheidet irgendetwas.
- **Zielreihe:** TSO-Day-Ahead-Windprognose (Energy-Charts, vor Abregelung),
  `workshop/interchange/2026-12-11_wind-calibration/forecast_wind_2025_without_september.csv`,
  Spalten `time_utc`, `Wind onshore`, `Wind offshore` (MW).
- **Stichprobe:** alle Stunden 2025 ohne September, Schnitt mit den Snapshots von
  `resources/de-backcast-2025/networks/backcast_2025.nc` (erwartet 8.040 h, keine Lücke; jede Lücke →
  Abbruch mit Meldung, nicht auffüllen). `assert` im Code: kein Monat 9 in der Stichprobe.
- **Ausrichtung:** alles in UTC, zeitzonenfrei (wie `n.snapshots` und `time_utc`). ERA5-Stunden sind
  Stundenwerte zum Zeitstempel (Momentanwert der Analyse); die Prognose ist der Stundenwert zum
  Stundenbeginn. Keine Verschiebung; Ausrichtung per exaktem Zeitstempel-Join. Die Prüfung „Korrelation
  mit Versatz −1/0/+1 h“ wird einmal für S1a **berichtet** (nicht entschieden); liegt das Maximum nicht
  bei 0, ist das ein Fehler der Ausrichtung → Methode anhalten, Ursache klären, im Register vermerken.
- **Modellkapazität:** `p_nom` der deutschen Generatoren nach `relocate_offshore` (M2.1), genau wie
  `calibrate()` sie setzt (offshore 9,5 GW gesamt, Ostsee 1.831/9.222). Kapazität über das Jahr
  konstant (Zubau 2025 nicht modelliert, wie in M2c „not handled“).

## 2. Bewertungsprotokoll (vorab fest)

Wörtlich aus dem Auftrag (`D_auftrag_autonom.md`, 0d):

> **Wind (Phase A):** Protokoll und Regel aus M2c (Kreuzvalidierung Monat für Monat gegen die Prognose,
> 11 Falten; angenommen nur bei signifikant kleinerem stündlichem RMSE, windreiche Stunden höchstens
> 2 % schlechter, August/Oktober nicht schlechter).

Wörtlich aus M2c („Fixed rules“, 4 und 5):

> **Evaluation protocol (fixed in advance):** leave-one-month-out on the hourly national series
> (11 folds). Metrics per held-out month: RMSE, MAE, |bias|, RMSE in the windiest quarter of hours,
> duration-curve error (mean |sorted model − sorted forecast|), correlation. Reported: mean over months,
> and August + October separately (the neighbours of the test week).

> **Acceptance rule (per technology, fixed in advance):** an option is accepted if
> (a) mean hourly RMSE drops and the paired monthly differences are significant (mean difference
> > 2 × its standard error over the 11 months), **and**
> (b) windy-hours RMSE is not worse by more than 2 %, **and**
> (c) Aug/Oct RMSE is not worse.
> Else it is rejected and the state stays as before. Never tune a parameter until the rule passes.

Für die Modell-Alternativen in Phase B gilt die Validierungswochen-Regel aus 0d (10.–16. März,
12.–18. Mai, 18.–24. August, 20.–26. Oktober 2025; täglicher Preis-MAE gepaart über 28 Tage,
< 2 Standardfehler). Für Strang W **entscheidet sie nicht**: die Übernahme des M2c-Ergebnisses ist ein
entschiedener Schritt, ihre Validierungswerte werden nur berichtet (0f, Punkt 4 „nach der Wind-Übernahme“).

### 2.1 Falten

11 Falten, je gehaltener Monat m ∈ {1,…,8,10,11,12}. **Alle** fitbaren Parameter einer Kandidaten-
Konfiguration (auch die bereits angenommener Vorschritte) werden in jeder Falte **gemeinsam nur auf den
10 Trainingsmonaten** dieser Falte gefittet und auf Monat m ausgewertet. Kein Parameter aus einem Fit
auf der ganzen Stichprobe geht in eine Falte ein. Die Referenz (aktueller Stand) wird mit demselben
Code, denselben Falten und denselben Metriken neu gerechnet (die Zahlen in `cv/cv_summary.csv` des
Bestands sind wegen der geänderten Definition der windreichen Stunden **nicht** direkt vergleichbar).

Fitverfahren: kleinste Quadrate auf der stündlichen nationalen Reihe (MW), ungewichtet.
- Lineare Formen (Kurven, S0, S2): `scipy.optimize.lsq_linear` wie `fit_wind.solve` (Anstiege ≥ 0,
  Summe ≤ 1, Glättungsstrafe 0,03 mit derselben Normierung `smooth · P_tot · √N`).
- Nichtlineare Formen (S1b, S1c, S4, S8.x): `scipy.optimize.least_squares(method="trf")` mit den
  plausiblen Bereichen als harte Grenzen; Start = Bereichsmitte (bzw. Wert des Vorschritts);
  zusätzlich ein grobes Gitter (≥ 9 Punkte je Parameter, bei 2 Parametern 9 × 9) als Startpunktsuche,
  damit kein lokales Minimum entscheidet.

### 2.2 Metriken je gehaltenem Monat m

Fehler `e_t = ŷ_t − y_t` in MW, `y` Prognose, `ŷ` Modell national, t ∈ Stunden von m; Ausgabe in GW.

| Metrik | Definition |
|---|---|
| `rmse_gw` | √mean(e²) |
| `mae_gw` | mean |e| |
| `abs_bias_gw` | |mean e| (je Monat; gemittelt wird der Betrag) |
| `rmse_windy_gw` | RMSE über die Stunden von m mit `y_t ≥ Q75_m(y)`, Q75 = 75-%-Quantil der **Prognose desselben Monats m** (`numpy.quantile`, Methode „linear“; Gleichstand zählt als windreich). Damit hat jeder Monat ≈ 25 % windreiche Stunden (geändert gegenüber `cv_timeseries.py`, das das Jahresquantil nutzte; Grund: dort haben Sommermonate fast keine windreichen Stunden, und die Metrik hängt am Jahresmix). |
| `duration_gw` | mean |sort(ŷ) − sort(y)| (Dauerlinienfehler) |
| `corr` | Pearson-Korrelation ŷ, y |

Berichtet je Option: Mittel über 11 Monate (für `abs_bias` Mittel der Beträge), Standardabweichung
der Monats-RMSE, August und Oktober einzeln und ihr Mittel. Datei `cv/<option>_months.csv` (eine Zeile
je Technologie × Monat × Konfiguration) und `cv/<option>_summary.csv`.

### 2.3 Annahme-Regel, genau (je Technologie getrennt)

Kandidat K gegen Referenz R (beide nach 2.1 gerechnet), `d_m = RMSE_K,m − RMSE_R,m`, m = 11 Monate:

- **(a)** `d̄ = mean(d_m) < 0` **und** `|d̄| > 2 · SE`, `SE = sd(d_m, ddof=1) / √11`.
- **(b)** `mean_m(rmse_windy_K) ≤ 1,02 · mean_m(rmse_windy_R)`.
- **(c)** `(RMSE_K,Aug + RMSE_K,Okt)/2 ≤ (RMSE_R,Aug + RMSE_R,Okt)/2` — **Mittel** der beiden
  Monate, nicht jeder einzeln. Grund: die Testwoche liegt zwischen beiden; ein einzelner Monatswert ist
  stärker vom Wetter des Monats verrauscht als das Paar; so berichtete es auch der Bestand
  (`rmse_aug_oct_gw`). Gleichstand gilt als „nicht schlechter“.
- **(d, Bereich)** Kein gefitteter Parameter „am Rand“ (Abschnitt 5). Sonst verworfen, Bereich wird nicht
  erweitert.

Alle Vergleiche auf ungerundeten Werten. Angenommen nur, wenn (a) ∧ (b) ∧ (c) ∧ (d). Sonst verworfen,
der Stand bleibt. Kein Nachjustieren eines Parameters, um die Regel zu bestehen (M2c Regel 5). Fehlt eine
Metrik (z. B. NaN), entscheidet der Entscheidungs-Subagent nach 0b (Kriterien: AGENTS.md, Physik/Quelle,
Fehler außerhalb der Stichprobe, weniger Parameter; nie Scores).

### 2.4 Kettenregel (S1 offshore, S6 onshore)

1. **Innerhalb der Kette** wird jeder Schritt gegen den **vorigen Kettenschritt** nach 2.3 geprüft und
   behalten oder verworfen; der nächste Schritt baut auf dem letzten behaltenen auf.
2. **S1a** (bzw. S6a) ist der Kettenanfang ohne gefitteten Pegel; er wird nicht nach 2.3 geprüft, nur
   berichtet (gegen den aktuellen Stand).
3. **Fertige Kette gegen aktuellen Stand:** nach dem letzten Kettenschritt (offshore: nach S1e; onshore:
   nach S6c) wird die Kette nach 2.3 gegen den aktuellen Stand (Kurve auf `p_max_pu`, offshore nach S0)
   geprüft. Nur dann ersetzt sie `f_off` bzw. `f_on`.
4. **S2** wird gegen den **besseren Bezug** geprüft: die angenommene Kette, sonst den aktuellen Stand.
5. Ist weder Kette noch S2 angenommen, laufen die Optionen, die eine Windgeschwindigkeit brauchen (S5,
   S8.1, S8.2, S3, S4), **als weitere Kettenschritte** (gegen den vorigen Kettenschritt, Regel 1); nach
   jedem behaltenen Schritt wird die verlängerte Kette erneut nach 3. gegen den aktuellen Stand geprüft.
   Optionen auf der Kurve (S8.4) laufen gegen den aktuellen Stand.
6. Ist die Kette/S2 angenommen, starten alle späteren Optionen von diesem Stand und werden gegen ihn
   geprüft.

## 3. Reihenfolge (aus 0f, unverändert)

**S0 → S1a → S1b (nur Variante ii) → S1c → S1d → S1e → S2 → S5 → S8.4 → S8.1 → S6 onshore mit
S6a–S6c (= S1a–S1c onshore) → Rest in dieser Reihenfolge: S3 → S4 → S8.2 → S8.3.**

Nur wenn danach Zeit bleibt (nicht in 0f, daher optional, am Ende): onshore S5, onshore S2, onshore S8.4,
S8.1, S8.2 (Reihenfolge wie offshore).

**Ausgelassen (fest):** S1b (i) (braucht Global Wind Atlas, D2-kurz lädt ihn nicht), S1f (nur falls D1
eine Meeresoberflächentemperatur meldet **und** Zeit bleibt; dann nach S1e), S7 (braucht Prognosen je
Regelzone), S3 (a) Zellaggregation (D1 liefert nach 0f nur Knotenmittel, keine Zellreihen).

Abhängigkeiten, die die Reihenfolge stützen: S1c braucht `v_r` aus S1a; S2 nutzt `v_hub` aus S1a;
S4 setzt S1c voraus (nur wenn S1c behalten); S8.3 nur onshore, also nach S6. Keine Änderung der
Reihenfolge nötig.

Nach 0f darf der Orchestrator bei Zeitüberschreitung S3, S4, S8.2, S8.3 als „ausgelassen (Zeit)“ führen.

## 4. Daten

| Kürzel | Inhalt | Pfad |
|---|---|---|
| Y | Zielreihe | `workshop/interchange/2026-12-11_wind-calibration/forecast_wind_2025_without_september.csv` |
| N | Netz vor `calibrate()`: Generatoren, `p_nom`, `p_max_pu`, Busse | `resources/de-backcast-2025/networks/backcast_2025.nc`, danach `calibration.relocate_offshore(n)` |
| D1 | Knotenmittel je deutschem Bus (offshore je Bus und Träger `offwind-ac`/`-dc`/`-float`, soweit vorhanden; onshore je Bus): `wnd100m` (m/s), `wnd_shear_exp` (–), `wnd_azimuth`, `temperature` (°C, D1-NOTES; Korrektur 2026-12-11, siehe Abschnitt 11), stündlich UTC, zellgewichtet mit `availability_matrix_<träger>.nc` (Gewicht wie in D1-README) | `workshop/interchange/2026-12-11_wind-timeseries/data_weather/‹datei›` + README |
| D2 | Flottenparameter, Schema `group, item, quantity, value, low, high, unit, source, retrieved, status` | `workshop/interchange/2026-12-11_wind-timeseries/data_fleet/‹datei›.csv` |
| T | Referenz-Leistungskurve | atlite `resources/windturbine/NREL_ReferenceTurbine_2020ATB_5.5MW.yaml` (Paket in `.pixi/envs/default/…/atlite/`) |

Vorbedingungen der Daten (sonst Option nicht rechnen, Meldung an den Orchestrator):
- Jeder deutsche Bus mit onwind-/offwind-Generator hat in D1 eine Reihe; keine NaN in der Stichprobe.
- `wnd_azimuth` als **zirkuläres** Knotenmittel (über u/v-Komponenten bzw. sin/cos) und mit dokumentierter
  Konvention (Richtung „aus“ oder „nach“, Grad oder Radiant). Ist es ein arithmetisches Mittel von
  Winkeln oder die Konvention unklar → S4 „ausgelassen (Daten)“.
- **September:** D1 ist nach 0f auf 2025 ohne September beschränkt. Für die Übernahme ins Modell
  (Testwoche) braucht die Kette das Wetter vom 13.–21. September (Vorlauf + Testwoche). Wetter ist
  erlaubt (AGENTS.md). Vor der Übernahme wird D1 mit demselben Skript und denselben Gewichten für
  September 2025 (ganzer Monat) ergänzt. Geht das nicht, wird die Kette **nicht** übernommen (die
  Testwoche muss mit derselben Methode laufen, die validiert wurde) und der Stand bleibt bei den Kurven.

### Aggregation Bus → national

`ŷ_t = Σ_(b,c) P_(b,c) · cf_(b,c)(t)`, `P_(b,c)` = Summe `p_nom` aller deutschen Generatoren mit Träger c
(alle Jahrgänge) am Bus b nach `relocate_offshore`, also genau die Gewichte, die `calibrate()` setzt.
`cf ∈ [0, 1]` ist Verfügbarkeit je Einheit `p_nom`. Offshore: c ∈ {offwind-ac, offwind-dc, offwind-float},
onshore: c = onwind. Hat D1 nur eine Reihe je Bus (nicht je Träger), gilt sie für alle Träger am Bus
(Register).

## 5. Parameter, Bereiche, Rand-Regel, Budget

**Rand-Regel:** Ein gefitteter Parameter liegt „am Rand“, wenn er im Fit auf der ganzen Stichprobe
**oder** in mindestens 6 der 11 Falten näher als 1 % der Bereichsbreite an einer Grenze liegt
(z. B. α ≤ 0,8525 oder ≥ 1,0975). Dann wird die Option **verworfen**; der Bereich wird nicht erweitert.
Gilt auch für Untergrenzen 0 (Effekt „nicht gebraucht“ → Option ohne Wirkung → verworfen).
Bei S2 (Kurvenanstiege ≥ 0) gilt die Rand-Regel nicht für einzelne Anstiege (Monotonie-Nebenbedingung,
kein physikalischer Bereich), nur für `Σ Anstiege ≤ 1`, falls diese bindet.

**Budget:** höchstens 10 gefittete Zahlen je Technologie im Endstand. Eine Option, die den Endstand über
10 heben würde, wird nicht gerechnet („ausgelassen (Budget)“). Zählung im Endstand:

| | offshore (Kette) | offshore (S2-Pfad) | onshore (Kette) |
|---|---|---|---|
| Kern | α, d (2) | g: 8 Anstiege | α_on, d_on (2) |
| S4 statt d | +3 (4 statt 1) | – | – |
| S8.1 | +1 | +1 | +1 (optional) |
| S8.2 | +1 | +1 | +1 |
| S8.3 | – | – | +2 |
| S8.4 | +2 | +2 → Budget prüfen | +2 (optional) |
| Max. | 9 | 10 (Budget wird in der Reihenfolge verbraucht: 8 + S8.4 = 10, danach S8.1/S8.2 „ausgelassen (Budget)“; ohne S8.4 höchstens 8 + S8.1 + S8.2) | 8 |

## 6. Optionen im Einzelnen

Bezeichnungen: `v_b(t)` = D1-`wnd100m` am Bus, `α_s,b(t)` = D1-`wnd_shear_exp`, `h` = Flotten-Nabenhöhe.

### S0 – Saisonkurven offshore klären (0 Parameter zusätzlich)

- Referenz R = **eine** Kurve offshore (balanced-Knoten 0, .15, .3, .5, .7, .8855, Glättung 0,03, flach
  darüber), Kandidat K = Winter-/Sommer-Stufe (Okt–Mär / Apr–Sep, wie `wind_fit.yaml`), beide auf
  `p_max_pu` aus N, je Falte neu gefittet. Onshore bleibt eine Kurve (in M2.3 so entschieden).
- Richtung des Tests: die Stufe muss die einfachere Form nach 2.3 schlagen (Grund: 0b-Kriterium „weniger
  Parameter“ bei Gleichstand; die Stufe wurde in M2.3 nach Monatsenergie, nicht nach stündlichem RMSE
  gewählt). Ergebnis = „aktueller Stand offshore“ für alles Weitere.

### S1a – Flotten-Leistungskurve auf Nabenhöhe (0 Parameter)

`v_hub,b(t) = v_b(t) · (h_off / 100 m)^{α_s,b(t)}`; `cf_b(t) = P_fleet(v_hub,b(t))` (ohne den pauschalen
Faktor 0,8855: Wake und Verluste kommen in S1c/S1e).

**Generische Flotten-Leistungskurve aus spezifischer Leistung** (fest):
- Referenzform: atlite `NREL_ReferenceTurbine_2020ATB_5.5MW` (die Offshore-Turbine des Modells), normiert
  `p_ref(v) = POW(v)/5,5 MW`, linear interpoliert; Rotordurchmesser 175 m (Quelle: Name/Link der Datei,
  `2020ATB_NREL_Reference_5.5MW_175`), also `SP_ref = 5,5e6 / (π · 87,5²) = 228,7 W/m²`; Nennwind
  `v_r,ref = 10,0 m/s` (erste Geschwindigkeit mit POW = 5,5 in der Datei).
- Annahme konstanter Leistungsbeiwert bis Nennleistung (`P = ½ ρ c_p A v³`) ⇒ `v_r ∝ SP^{1/3}`:
  `v_r,fleet = v_r,ref · (SP_fleet / SP_ref)^{1/3}`.
- Flottenkurve durch Streckung der Referenz auf der Geschwindigkeitsachse:
  `P_fleet(v) = p_ref(min(v · v_r,ref / v_r,fleet, v_r,ref))` für `v < 25 m/s`, `0` für `v ≥ 25 m/s`
  (harte Abschaltung wie atlite; S1d ersetzt sie). Einschaltgeschwindigkeit streckt mit.
- Eingabe `SP_fleet = ‹D2: offshore specific_power, W/m²›` (kapazitätsgewichtet), `h_off = ‹D2: offshore
  hub_height, m›`. Ist SP `not_found`, aber `v_r` (kapazitätsgewichteter Nennwind) vorhanden: `v_r,fleet`
  direkt aus D2. Die aus SP und aus `v_r` abgeleiteten Werte werden berichtet, wenn beide da sind
  (Vorrang SP).
- **Ersatzregel D2 `not_found`:** die Werte der Modell-Turbine selbst (Status quo, keine neue Zahl):
  offshore `h = 120 m`, `SP = 228,7 W/m²` (NREL 5,5 MW), onshore `h = 80 m` und `SP` des Vestas V112 3 MW
  (`3,075e6 / (π · 56²) = 312 W/m²`, Rotor 112 m aus dem Typnamen, Leistung aus der atlite-Datei).
  Vermerk „Ersatz“ im Register.

Bericht: Kette S1a gegen aktuellen Stand (nur Information), Korrelation mit Versatz −1/0/+1 h.

### S1b – ERA5-Geschwindigkeitsfaktor, Variante (ii) (1 Parameter)

`v' = α · v_hub`, **α ∈ [0,85; 1,10]** (aus M2c; Begründung: dokumentierte Größenordnung der
ERA5-Abweichung über See/Küste in beide Richtungen, Richtung für Deutsche Bucht/Ostsee unbekannt, daher
getestet, nicht angenommen). Ein Faktor für alle Offshore-Busse.

### S1c – Wake als Geschwindigkeitsdefizit (1 Parameter)

`v_eff = v' · (1 − d · w(v'))`, `w(v) = 1` für `v ≤ v_r,fleet`, `w(v) = 1 − (v − v_r,fleet)/3` für
`v_r,fleet < v < v_r,fleet + 3`, `0` darüber. **d ∈ [0; 0,20]** (M2c; Wake-Verluste 10–20 % in dichten
Nordsee-Clustern, größte Wirkung bei mittlerem Wind; D2-Literaturwert wird nur berichtet, der Bereich
bleibt fest). α und d werden gemeinsam gefittet.

### S1d – Sturmabregelung (0 Parameter)

Statt harter Abschaltung bei 25 m/s: Faktor `s(v_eff) = 1` für `v_eff < 25`, `(30 − v_eff)/5` für
`25 ≤ v_eff < 30`, `0` ab 30 m/s; `cf = p_ref(…) · s` (Nennbereich bis 25 m/s, dann linear auf 0).
Quelle der Form: M2c-Tabelle („gradual decline 25–30 m/s“ realer Parks). Nur offshore.

### S1e – Verfügbarkeit und elektrische Verluste (0 Parameter)

`cf ← cf · η_avail · η_el`, `η_avail = ‹D2: offshore technical availability, Mitte der Spanne›`,
`η_el = ‹D2: offshore array/export electrical efficiency, Mitte der Spanne›`. **Ersatzregel:** fehlt
einer der beiden Werte in D2 (`not_found`), wird S1e **ausgelassen (Daten)**; keine Zahl ohne Quelle (die
Beispielspannen in M2c sind keine Quelle).

### S1f – Stabilität (nur bedingt)

Nur falls D1 eine Meeresoberflächentemperatur findet und Zeit bleibt: `α_s' = α_s + β · max(0, T_sea − T_air)…`
Form wird dann von einem neuen Methodenblatt-Nachtrag festgelegt **bevor** gerechnet wird (1 Parameter,
Vorzeichen physikalisch: stabile Schichtung T_air > T_sea → mehr Scherung). Standard: ausgelassen.

### S2 – Freie Flottenkurve auf der Windgeschwindigkeit (8 Parameter)

`cf_b(t) = g(v_hub,b(t))`, `g` monoton stückweise linear auf den Knoten **0, 3, 5, 7, 9, 11, 13, 15,
25 m/s** (8 Anstiege ≥ 0, `g(0) = 0`, `Σ ≤ 1`), Glättung 0,03 wie `fit_wind.py`, Fit mit `lsq_linear`
(linear in den Anstiegen: Basis `Σ_b P_b · clip((v − k_i)/Δk_i, 0, 1)`). Oberhalb 25 m/s: `0`, oder die
S1d-Rampe, falls S1d behalten. `g` ersetzt S1b, S1c, S1e (Pegel, Wake und Verluste stecken in `g`); die
Eingabe ist `v_hub` aus S1a ohne α. Bezug nach 2.4 Punkt 4. Bei Gleichstand bleibt die physikalische
Kette (weniger Parameter).

### S5 – Luftdichte (0 Parameter)

`v_ρ = v · (ρ/ρ₀)^{1/3}` (Normierung nach IEC 61400-12-1 für pitchgeregelte Anlagen), angewandt auf die
Eingangsgeschwindigkeit der Leistungskurve (vor S1b/S1c bzw. vor `g`). `ρ₀ = 1,225 kg/m³`
(ISA-Normdichte, Bezug der Herstellerkurven). `T_hub = T_2m − Γ · (h − 2 m)`, `Γ = 0,0065 K/m`;
`p_hub = 101325 Pa · (1 − Γ·h/288,15 K)^{g/(R_d Γ)}`, `g = 9,80665 m/s²`, `R_d = 287,05 J/(kg K)`
(Normatmosphäre ISA, Geländehöhe 0 m angenommen, D1 liefert keine Höhe); `ρ = p_hub / (R_d · T_hub)`.
`temperature` aus D1 (2-m-Lufttemperatur des Cutouts in °C laut D1; `T_2m[K] = T_2m[°C] + 273,15`). Kann die Saisonstufe ersetzen: Ist S5
angenommen und der Stand noch kurvenbasiert mit Stufe, wird nichts weiter getestet (S5 setzt eine
Windgeschwindigkeits-Kette voraus).

### S8.4 – Jahresgang statt Stufen (2 Parameter)

`cf'(t) = cf(t) · (1 + a·cos(2π·doy/365) + b·sin(2π·doy/365))`, doy = Tag im Jahr (1 Jan = 1), auf
[0, 1] begrenzt. **a, b ∈ [−0,15; 0,15]** (Begründung: die M2.3-Saisonkurven unterscheiden sich am Deckel
um 0,469 vs 0,579, also ≈ ±10 % um das Mittel; ±15 % lässt Raum, ohne beliebige Pegel zuzulassen).
- Ist der Stand kurvenbasiert: **eine** Kurve × Jahresgang statt Winter/Sommer-Kurven, Kandidat gegen
  den S0-Stand.
- Ist der Stand eine Kette/S2: Faktor auf deren Ausgang, gegen diesen Stand.
- Rand-Regel gilt für a und b einzeln (Vorzeichen frei, Grenze ±0,15).

### S8.1 – Schwankung (1 Parameter)

`σ_b(t)` = Standardabweichung von `v_hub,b` über das **zentrierte 3-h-Fenster** {t−1, t, t+1}
(`rolling(3, center=True)`, ddof = 0, Ränder mit verfügbaren Stunden).
`I_b(t) = σ_b(t) / max(v_hub,b(t), 3 m/s)`; `cf' = cf · max(0, 1 − k · I_b(t))`, **k ∈ [0; 0,5]**,
Vorzeichen physikalisch (Böigkeit/Streuung im Park → Leistung unter der Kurve des Mittelwerts).
Der 3-m/s-Boden verhindert Division durch ~0 unterhalb der Einschaltgeschwindigkeit.
Obergrenze 0,5: bei `I = 0,2` höchstens 10 % Abschlag (Annahme, Register).

### S6 – Onshore-Kette S6a–S6c (= S1a–S1c onshore)

- S6a: wie S1a mit `h_on = ‹D2: onshore hub_height›`, `SP_on = ‹D2: onshore specific_power›` (Ersatz:
  Vestas V112 des Modells, siehe S1a), D1-Onshore-Reihen (Gewichte `availability_matrix_onwind.nc`),
  harte Abschaltung bei 25 m/s (keine Sturmrampe onshore, M2c).
- S6b: `α_on ∈ [0,85; 1,10]` (wie S1b).
- S6c: `d_on ∈ [0; 0,20]` (Form wie S1c; gleicher Bereich, da M2c für onshore keinen eigenen nennt).
- Fertige Kette gegen `f_on` (eine Kurve) nach 2.4.3. Onshore-Glättung (A0.1) lief nicht → kein Vergleich.
- Optional später: S1e onshore nur, wenn D2 Onshore-Werte hat; S5, S2, S8.x onshore wie offshore.

### S3 (b) – zeitliche Glättung der Windgeschwindigkeit (0 Parameter)

`v_hub,b ← zentriertes 3-h-Mittel {t−1, t, t+1}` vor der Leistungskurve (räumliche Streuung eines
Parkclusters). S3 (a) (Zellaggregation) ausgelassen (keine Zellreihen).

### S4 – Richtungsabhängige Wakes (4 Parameter, gedämpft; nur wenn S1c behalten)

Sektoren nach der Richtung, **aus der** der Wind kommt (Umrechnung aus `wnd_azimuth` nach D1-README):
N [315°, 45°), O [45°, 135°), S [135°, 225°), W [225°, 315°). `d → d_s(t)`, **d_s ∈ [0; 0,25]**;
Strafe `λ · Σ_s (d_s − d̄)²` mit `λ` = Glättungsgewicht der Kurve (0,03, Normierung wie
`fit_wind.penalty`: `0,03 · P_tot · √N`), nicht getunt; `d̄` = gemeinsamer Wert (wird mitgefittet).

### S8.2 – Rampe / Verzögerung (1 Parameter)

Kausaler Tiefpass erster Ordnung je Bus auf `cf`: `ŷ_b(t) = ŷ_b(t−1) + (1 − e^{−1/τ}) · (cf_b(t) − ŷ_b(t−1))`,
**τ ∈ [0; 3] h** (Auftrag S8.2), τ = 0 ⇒ keine Änderung. Kausal, weil der Mechanismus eine Verzögerung
ist (Anlagen- und Prognosereaktion). Läuft über das ganze Jahr ab 1. Januar 2025 00:00 UTC (Start
`ŷ = cf`), auch über den September hinweg (Wetter erlaubt), Metriken nur auf Stichprobenstunden.

### S8.3 – Tagesgang der Stabilität, nur onshore (2 Parameter)

`α_s' = α_s + A(doy) · cos(2π · h_sol/24)`, `h_sol = Stunde UTC + Länge_b/15` (Sonnenzeit, Maximum um
Mitternacht, nachts stabiler), `A(doy) = c₀ + c₁ · cos(2π · (doy − 172)/365)` (stärkster Tagesgang um
den 21. Juni). **c₀ ∈ [0; 0,15]**, **c₁ ∈ [0; 0,10]**, Vorzeichen physikalisch festgelegt (≥ 0).
Bereich-Begründung: ERA5-Scherexponent liegt typisch bei 0,1–0,4; ein zusätzlicher Tagesgang von mehr als
±0,15 wäre größer als der Abstand neutral–stabil (Annahme, Register). Vor S6a: `v_hub` mit `α_s'`.

## 7. Zeitreihen-Merkmale und Fenster (Übersicht)

| Merkmal | Option | Fenster / Form | Zentriert? |
|---|---|---|---|
| Nabenhöhenwind `v_hub` | S1a, S6a | stündlich, Potenzgesetz mit `wnd_shear_exp` | – |
| Luftdichte ρ | S5 | stündlich aus `temperature`, ISA | – |
| Schwankung σ, I | S8.1 | 3 h, {t−1, t, t+1}, Std. ddof 0 | ja |
| geglättete Geschwindigkeit | S3 (b) | 3 h, {t−1, t, t+1}, Mittel | ja |
| Rampe / Verzögerung | S8.2 | exponentiell, τ ∈ [0, 3] h | nein (kausal) |
| Windrichtungssektor | S4 | stündlich, 4 Sektoren | – |
| Tagesgang | S8.3 | 24-h-Harmonische × Jahresharmonische | – |
| Jahresgang | S8.4 | 1. Harmonische des Jahres | – |

Zentrierte Fenster sind zulässig: das Wetter der ganzen Woche ist vor dem Lösen bekannt (Auftrag S8).
Fenster werden auf der lückenlosen Jahresreihe (inkl. September-Wetter, sobald ergänzt) berechnet, nicht
auf der Stichprobe mit Lücke; ohne September-Wetter haben die Stunden am 31. August 23:00 und 1. Oktober
00:00 ein verkürztes Fenster (Ränder mit verfügbaren Stunden).

## 8. Übernahme ins Modell (Orchestrator, Ende von Strang M)

- Endstand je Technologie mit den Parametern aus dem **Fit auf der ganzen Stichprobe** (11 Monate)
  rechnen, für **alle Stunden 2025** (inkl. September und Vorlauftage: physikalisch aus dem Wetter, darf
  dort ausgewertet werden; kein beobachteter Wert der Testwoche wird benutzt).
- Datei `workshop/wind_availability_2025.csv.gz`: Index `time_utc` (stündlich, zeitzonenfrei UTC, 8.760
  Zeilen), eine Spalte je ersetztem deutschem (Bus, Träger) mit Namen `"<bus>|<carrier>"`
  (z. B. `DE0 18AC|offwind-ac`), Werte `cf ∈ [0, 1]` = `p_max_pu`, 4 Nachkommastellen.
- `calibrate()`: `relocate_offshore(n)` → `apply_wind_availability(n)` (setzt `p_max_pu` aller deutschen
  Generatoren, deren `"<bus>|<carrier>"` in der Datei steht, für `n.snapshots`; alle Jahrgänge eines Busses
  teilen die Reihe; fehlende Spalte oder Stunde → Fehler, kein stilles Auslassen) → `apply_wind_curves(n)`
  **nur noch** für Technologien, die nicht durch die Datei ersetzt sind (Zeilen der ersetzten Technologie
  aus `wind_calibration.csv` entfernen oder überspringen; nie doppelt anwenden). Beide Läufe (grid,
  market), jede Woche, nur deutsche Generatoren; Nachbarn unverändert.
- Beide Dateien unter `backcast: calibration_data` in `config/config.backcast.yaml`.
- Bleibt offshore nach S0 bei Kurven (Kette verworfen), ändert sich höchstens `wind_calibration.csv`.

## 9. Ausgaben der Options-Subagenten

`cv/<option>_months.csv`, `cv/<option>_summary.csv` (Metriken 2.2 für K und R, `d̄`, `SE`, Prüfungen
(a)–(d) als Spalten `rule_a … rule_d`, gefittete Parameter je Falte und auf der ganzen Stichprobe), eine
Grafik (stündlicher CV-RMSE je Monat, K vs R, Workshop-Stil), ein Absatz Lesart. **Keine Entscheidung**
durch den Options-Subagenten; die Regel wendet der Orchestrator mechanisch an.

## 10. Annahmen für das Register

```csv
id,schritt,annahme,grund,quelle,wirkung
W01,M2c Methode,"Windreiches Viertel je gehaltenem Monat: Stunden mit Prognose >= 75-%-Quantil der Prognose desselben Monats","Jedes Monatsfenster hat gleich viele windreiche Stunden; Jahresquantil leert Sommermonate","Auftrag Orchestrator; M2c Regel 4","Metrik (b); Referenz wird neu gerechnet"
W02,M2c Methode,"Regel (c): Mittel von August- und Oktober-RMSE nicht größer (nicht jeder Monat einzeln); Gleichstand zählt als nicht schlechter","Testwoche liegt zwischen beiden Monaten; Paar weniger verrauscht; wie rmse_aug_oct_gw im Bestand","M2c Regel 5; cv_timeseries.py","Annahme-Regel"
W03,M2c Methode,"Signifikanz (a): mittlere gepaarte Differenz < 0 und |Mittel| > 2 SE, SE = sd(ddof=1)/sqrt(11)","Vorab festgelegt","M2c Regel 5","Annahme-Regel"
W04,M2c Methode,"Alle Parameter (auch angenommener Vorschritte) werden je Falte gemeinsam nur auf den 10 Trainingsmonaten gefittet","Kein Informationsfluss aus dem gehaltenen Monat","M2c Regel 4","CV ehrlich"
W05,M2c Methode,"Parameter am Rand: < 1 % der Bereichsbreite an einer Grenze im Gesamtfit oder in >= 6 von 11 Falten -> Option verworfen","Bereich wird nie erweitert","M2c Parameter budget","Verwerfen"
W06,S0,"S0-Richtung: eine Kurve ist Referenz, die Winter/Sommer-Stufe muss sie nach der Regel schlagen","Bei Gleichstand weniger Parameter; Stufe in M2.3 nur nach Monatsenergie gewählt","D_auftrag 0b Kriterium 4","Möglicher Wegfall der Offshore-Saisonkurven"
W07,S1a,"Generische Flottenkurve: atlite NREL 2020ATB 5.5 MW (Rotor 175 m, SP_ref 228,7 W/m², v_r,ref 10,0 m/s) auf der Geschwindigkeitsachse gestreckt, v_r = 10,0*(SP/228,7)^(1/3)","Konstanter Leistungsbeiwert bis Nennleistung; Referenz ist die Offshore-Turbine des Modells","atlite resources/windturbine/NREL_ReferenceTurbine_2020ATB_5.5MW.yaml","Form der Leistungskurve"
W08,S1a/S6a,"Ersatz bei D2 not_found: Nabenhöhe und SP der Modell-Turbine (offshore 120 m, 228,7 W/m²; onshore Vestas V112 80 m, 312 W/m²)","Keine neue Zahl ohne Quelle; Status quo","atlite Turbinendateien; config.default.yaml renewable","Nur falls D2 fehlt"
W09,S1a,"Nabenhöhenwind per Potenzgesetz mit dem Knotenmittel von wnd_shear_exp auf das Knotenmittel von wnd100m","D1 liefert nur Knotenmittel","D_auftrag 0f (D1 eingeschränkt)","Leichte Verzerrung gegenüber Zellrechnung"
W10,S1a,"Kein pauschaler Faktor 0,8855 in der Kette; Wake und Verluste nur über S1c und S1e","Sonst doppelt gezählt","config.default.yaml correction_factor","Pegel der Kette"
W11,Aggregation,"National = Summe p_nom(Bus,Träger) nach relocate_offshore × cf; Kapazität über 2025 konstant","Gleiche Gewichte wie calibrate()","workshop/calibration.py; M2c not handled","Zubau 2025 nicht abgebildet"
W12,Aggregation,"Liefert D1 nur eine Reihe je Bus, gilt sie für alle Offshore-Träger am Bus","Datenlage D1","D1-README","gering"
W13,S1b,"Variante (ii), alpha in [0,85; 1,10], ein Faktor für alle Busse einer Technologie","Variante (i) braucht Global Wind Atlas, nicht geladen","M2c; D_auftrag 0f","Pegel/Form"
W14,S1c,"Wake-Defizit d in [0; 0,20], Wirkung linear ausblendend zwischen v_r und v_r+3 m/s; onshore gleicher Bereich","M2c-Tabelle; onshore kein eigener Bereich in M2c","M2c","Form bei mittlerem Wind"
W15,S1d,"Sturmrampe linear 1 -> 0 zwischen 25 und 30 m/s, nur offshore","M2c-Tabelle","M2c","Starkwindstunden"
W16,S1e,"Verfügbarkeit und elektrische Verluste nur aus D2 (Mitte der Spanne); fehlt ein Wert, S1e ausgelassen","Keine Zahl ohne Quelle; M2c-Spannen sind Beispiele","D_auftrag 0.3","Pegel"
W17,S2,"Knoten 0,3,5,7,9,11,13,15,25 m/s, Glättung 0,03, Eingang v_hub ohne alpha; ersetzt S1b, S1c, S1e","M2c S2; Gewicht wie fit_wind.py balanced","M2c; workshop/wind_fit.yaml","8 Parameter"
W18,S5,"Luftdichte aus 2-m-Temperatur mit ISA-Gradient 0,0065 K/m, Druck ISA auf Nabenhöhe, Geländehöhe 0 m, rho0 1,225 kg/m³, v*(rho/rho0)^(1/3)","D1 ohne Geländehöhe und Druck","ISA; IEC 61400-12-1","Onshore Süddeutschland Dichte überschätzt"
W19,S8.4,"Jahresgang a*cos + b*sin (Periode 365 d), a, b in [-0,15; 0,15]","M2.3-Saisonkurven unterscheiden sich um etwa ±10 %","wind_calibration.csv M2.3","Saisonpegel"
W20,S8.1,"Schwankung: Std. von v_hub über zentrierte 3 h, I = sigma/max(v,3 m/s), Abschlag (1 - k I), k in [0; 0,5]","Physikalisches Vorzeichen; Obergrenze = max. 10 % bei I = 0,2 (Annahme ohne Quelle)","D_auftrag S8.1","Böige Stunden"
W21,S3,"Nur S3 (b) zentriertes 3-h-Mittel; S3 (a) Zellaggregation ausgelassen","D1 liefert keine Zellreihen","D_auftrag 0f","-"
W22,S4,"4 Sektoren nach Herkunftsrichtung, d_s in [0; 0,25], Strafe 0,03 wie Kurvenglättung; nur bei zirkulärem Knotenmittel der Richtung","Arithmetisches Mittel von Winkeln ist falsch","M2c S4","Sonst ausgelassen"
W23,S8.2,"Kausaler Tiefpass 1. Ordnung, tau in [0; 3] h, über das ganze Jahr ab 1.1.2025","Verzögerung ist kausal","D_auftrag S8.2","Rampen"
W24,S8.3,"Tagesgang des Scherexponenten nur onshore: (c0 + c1 cos(2pi(doy-172)/365)) cos(2pi h_sol/24), c0 in [0; 0,15], c1 in [0; 0,10]","Nachts stabiler, stärkster Tagesgang im Sommer; Bereich als Annahme","D_auftrag S8.3","Nachtstunden onshore"
W25,Ausrichtung,"ERA5- und Prognose-Stundenwerte per gleichem UTC-Zeitstempel verbunden, ohne Versatz; Versatz-Check -1/0/+1 h bei S1a nur berichtet","Beide stündlich, Zeitstempel = Stundenbeginn","forecast CSV time_utc; n.snapshots","Timing"
W26,Übernahme,"September-Wetter (13.–30.9.) wird vor der Übernahme mit dem D1-Skript ergänzt; geht das nicht, wird die Kette nicht übernommen","Testwoche muss mit der validierten Methode laufen; Wetter erlaubt","AGENTS.md; D_auftrag 0f","Hand-in"
W27,Übernahme,"apply_wind_availability ersetzt p_max_pu je (Bus, Träger); apply_wind_curves danach nur für nicht ersetzte Technologien","Keine Doppelanwendung","M2c Implementation outline","Modell"
W28,Reihenfolge,"Ist weder Kette noch S2 angenommen, laufen S5, S8.1, S3, S4, S8.2 als weitere Kettenschritte, die verlängerte Kette wird jeweils erneut gegen den aktuellen Stand geprüft","M2c sagt nicht, worauf Geschwindigkeits-Optionen ohne angenommene Kette aufbauen","Methoden-Subagent","Reihenfolge"
W29,Budget,"Max. 10 gefittete Zahlen je Technologie im Endstand; Option, die darüber führt, wird nicht gerechnet","M2c Parameter budget","M2c","Im S2-Pfad nach angenommenem S8.4 keine weiteren Parameter-Optionen"
```

## 11. Korrekturen nach der Festlegung (Regel 0.5: nur bei Fehler)

- 2026-12-11, Orchestrator: D1 liefert `temperature` in °C, nicht in K (D1-NOTES). Abschnitt 4 und S5
  korrigiert: `T_2m[K] = T_2m[°C] + 273,15`. Reine Einheitenkorrektur, keine Änderung an Formel,
  Parametern oder Regel; gemeldet vom Options-Subagenten S0 vor jeder S5-Rechnung.
