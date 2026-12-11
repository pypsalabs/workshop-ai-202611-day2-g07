# B4b – stündliches Flow-based Market Coupling (nur Marktlauf): Umsetzung und Offline-Test

Methode: `method_B4/METHOD.md` Abschnitt 2 (bindend). Keine fitbaren Parameter. Kein Snakemake-Lauf, keine
Scores, keine Daten der Testwoche. Nicht eingebaut: `workshop/calibration.py` und
`data/custom_extra_functionality.py` sind unverändert; die Einbau-Zeilen stehen unten.

## Dateien
- `workshop/flowbased.py` – `prepare_flowbased(n)` (2.3–2.9, dann Topologie 2.8),
  `add_flowbased_constraints(n, snapshots)` (2.10), `write_flowbased_domain(n, path)` (Kopie zur Prüfung),
  `coefficients(ds)` (Koeffizient je Link/CNE/Stunde).
- `B4b_flowbased/test_flowbased.py` – Offline-Test (Reihenfolge wie `solve_week.py`).
- Testausgaben: `test_result_<woche>_highs.json`, `net_positions_<woche>.csv`, `flowbased_domain_<woche>.nc`,
  `solver_highs.log`.

## Umsetzung (je Abschnitt)
- **2.2 Zonen:** Land, LU → DE-LU; Core = DE-LU, AT, BE, CZ, FR, NL, PL; CH, DK außerhalb.
- **2.3 Nodale PTDF:** `sub_network.calculate_PTDF()` (PyPSA 1.2.4, `x_pu_eff`) je AC-Teilnetz,
  zusammengesetzt zu 221 × 125, zwischen Teilnetzen 0. Gerechnet auf einer Kopie nur aus AC-Knoten und
  Leitungen (gleiche Leitungstypen/Länge/num_parallel → gleiche Reaktanzen), damit `find_bus_controls` das
  Marktnetz nicht verändert (Weg, nicht Inhalt, weicht von 2.3 ab; Test: identisch mit einer unabhängig
  aus `x` gerechneten PTDF).
- **2.4 GSK:** `A_b = Σ p_nom·p_max_pu` aller Generatoren außer `load shedding` + Speicherwasser (`hydro`),
  ohne PHS; Anteil je Zone und Stunde; Ersatz Lastgewichtung bei `Σ A = 0` (kam nicht vor).
- **2.5 Zonale PTDF:** `PTDF_z[t,l,z] = Σ_b PTDF_n[l,b]·GSK_b,z(t)`.
- **2.6 F0:** zonen-ausgeglichener Basisfall genau nach Formel (Prüfung: Σ P0 je Zone = 0, < 1e-3 MW).
- **2.7 CNE:** (a) alle AC-Leitungen zwischen zwei Core-Zonen: 24; (b) innere Core-Leitungen mit
  `max − min` der Core-Spalten der zonalen PTDF (= max |zone-to-zone|) ≥ 5 % bei Fenstermittel der GSK: 140
  (Juni und Januar). Keine CNE an CH/DK.
- **2.9 RAM:** `Fmax = 0,7·s_nom`, `RAM± = max(0,7·Fmax, 0,9·Fmax ∓ F0)`.
- **2.8 Topologie:** `copperplate_buses` mit je einer Gruppe AT, BE, CH, CZ, DK, FR, NL, PL (nur AC-Knoten);
  31 zonenübergreifende AC-Leitungen → 14 Links `fb_<z0>_<z1>` (carrier `fb_exchange`, Endknoten und
  Zonenreihenfolge = bus0/bus1 der ersten Leitung des Paares, `p_min_pu = −1`); Core-Paare `p_nom = inf`,
  Paare mit CH/DK `0,7·Σ s_nom`. DC-Links zwischen Zonen (3) unverändert. `n.meta["b4_ntc"]` wird
  umgeschrieben: CH `{fb_CH_DE-LU: −1}`, DK `{relation/2505320-400-DC: −1, fb_DE-LU_DK: +1}` (B4 bleibt
  aktiv, `add_ntc_limits` braucht keine Änderung). Die Spalte `buses.zone`, die `copperplate_buses` anlegt,
  wird wieder entfernt (`merge_price_zone` legt sie neu an). Nach `merge_price_zone` hat der Marktlauf
  **keine Leitung** mehr (nur Links).
- **Datenweg:** `n._backcast_fb` (xarray.Dataset: `ptdf_z (snapshot, cne, zone)`, `ptdf_dc (cne, dclink)`,
  `ram_pos`, `ram_neg`, `f0 (snapshot, cne)`, `fmax`, `cne_type`, `cne_z2z_mean`, `link_z0/link_z1/link_is_dc
  (link)`, `gsk (snapshot, bus)`, `bus_zone`, `ptdf_n (cne, bus)`; ≈ 3,8 MB als netCDF);
  `n.meta["b4b"]` (JSON: Zahl CNE a/b, FRM, minRAM, Schwelle, Teilnetze mit Zonen, Slack, Austausch-Links
  mit ersetzten Leitungen, DC-Links, entfernter DC-Link innerhalb DK).
- **2.10 Constraint:** `c[t,l,k] = PTDF_z[l,z0,t] − PTDF_z[l,z1,t]` (+ `PTDF_n[l,b1] − PTDF_n[l,b0]` für DC),
  `FB-cne-upper: Σ_k c·Link-p ≤ RAM⁺`, `FB-cne-lower: ≥ −RAM⁻`, Dimensionen (snapshot, cne), alle Snapshots
  inkl. Vorlauf. Der Hook prüft, dass alle Link-Namen beim Lösen vorhanden sind.

## Befunde zum Methodenblatt (gemeldet, nichts stillschweigend geändert)
1. **Vierter DC-Link.** Das Blatt (Kopf, 2.8 Punkt 3) nennt 3 DC-Links; das Netz hat 4.
   `relation/5487095-400-DC` (DK0 0AC → DK1 0AC, Storebælt) liegt **innerhalb** der Zone DK und wird von
   `copperplate_buses` (2.8 Punkt 1) entfernt bzw. durch Kupfer ersetzt – folgt aus 2.8.1, widerspricht aber
   dem Wortlaut „DC-Links bleiben unverändert“. Folge im Netzlauf: der Link fehlt im Marktnetz, also hält
   `apply_redispatch` ihn nicht auf Marktfahrplan (`isin(market.links.index)`); er ist im Netzlauf frei.
   Klein, aber zu vermerken.
2. **DK über zwei AC-Teilnetze.** `DK1 0AC` ist ein eigenes AC-Teilnetz (nur über DC angebunden: DK1→DE und
   Storebælt). Die Zone DK liegt also in zwei Teilnetzen (Hauptnetz 124 Knoten, Slack `AT0 0AC`). Der GSK-Anteil
   von `DK1 0AC` an DK ist 28–38 % (Juni, Mittel 32 %); dieser Anteil einer DK-Netto-Position wirkt in der
   zonalen PTDF wie eine Einspeisung am Slack `AT0 0AC` → die DK-Spalte der zone-to-zone-PTDF ist **nicht
   slack-unabhängig** (2.3 setzt das voraus). Laut 2.3 nur vermerkt, keine Sonderbehandlung. DK-Leitungen sind
   keine CNE; die Wirkung betrifft die Core-CNE über `PTDF_z[·,DK]`. Ebenso ist F0 für diesen Teil
   slack-abhängig (DK-Bilanz je Zone, nicht je Teilnetz).
3. **Linkname.** Beispiel im Blatt `fb_DE-LU_CH`; umgesetzt nach der Regel „Endknoten = bus0/bus1 der ersten
   Leitung“, daher `fb_CH_DE-LU`, `fb_FR_DE-LU`, `fb_CZ_DE-LU`, `fb_AT_DE-LU`, `fb_BE_DE-LU` (Vorzeichen in
   `b4_ntc` entsprechend −1). Kein Fehler, nur Klarstellung.
4. **CNE-Zahl (b) = 140** liegt über der Schätzung 30–120 (2.11); Zeilen 70 848 statt ≤ 63 000. Kein Fehler.
5. **Zeilensummen der nodalen PTDF** sind bei einem Slack-Knoten keine sinnvolle Prüfgröße (Spanne −66…37,
   nur berichtet). Stattdessen geprüft: Knotenbilanz `K·PTDF = I − e_slack` (Fehler 1,8e-14), Transfer
   bus0→bus1 jeder Leitung erzeugt Fluss bus0→bus1 mit Faktor 0,081…1,000, |PTDF| ≤ 1.

## Testergebnis (HiGHS 1.15.1 ipm + Crossover, 4 Threads; Netz `backcast_2025.nc`, calibrate „market“ mit
den heute eingeschalteten Schritten B2, B2a, B3, B4; 216 Snapshots)

| Prüfung | 2025-06-23 | 2025-01-06 |
|---|---|---|
| Status | ok / optimal | ok / optimal |
| CNE (a) / (b) | 24 / 140 | 24 / 140 |
| FB-Zeilen / Zeilen gesamt nach Hook | 70 848 / 116 640 | 70 848 / 116 640 |
| Nicht-Null `FB-cne-upper` | 600 696 | 600 696 |
| Variablen | 583 416 | 583 416 |
| Σ GSK − 1 (max) | 7e-16 | 8e-16 |
| RAM⁺/(0,7·Fmax), RAM⁻/(0,7·Fmax) min | 1,00 / 1,00 | 1,00 / 1,00 |
| Anteil CNE-Stunden an minRAM (+ / −) | 18 % / 20 % | 20 % / 21 % |
| max \|F0\|/Fmax | 1,29 | 1,67 |
| zonale PTDF DE-LU→FR auf DE–FR-Leitungen (Richtung FR) | 0,028 / 0,15 / 0,23 (> 0) | gleich |
| größte FB-Verletzung nach Lösen | 8e-12 MW | 3e-12 MW |
| größte NTC-Verletzung CH / DK | 0 / 0 MW | 0 / 9e-13 MW |
| Anteil bindender CNE-Stunden | 2,7 % | 1,6 % |
| Σ_z NP_z (max \|·\|) | 4e-12 MW | 3e-12 MW |
| NP DE-LU min / Mittel / max (MW) | −12 078 / 1 993 / 22 998 | −4 071 / 7 512 / 16 152 |
| Lastabwurf | 0 MWh | 0 MWh |
| Zeit: prepare / Modellbau / Lösen / gesamt | 1,1 / 1,0 / 24 / 32 s | 1,0 / 1,0 / 24 / 32 s |
| Speicher (max RSS) | 1,5 GB | 1,5 GB |

Häufigste bindende CNE (Stunden): Juni 214 (DE–FR, a) 152, 99 (DE–FR) 144, 86 128, 134 (b) 124, 25 79;
Januar 86 126, 92 88, 7 71, 99 70, 14 64. Zum Vergleich (nur Hinweis, Datei
`results/…/2025-06-23/solved_market.nc` vom 14:20, B4-Stand): NP DE-LU B4 −13 182 / 2 473 / 29 618 MW;
Stunden mit |NP| > 15 GW B4 56, B4b 47. Die Lösezeit mit COPT wurde nicht gemessen (während des Tests lief
ein Snakemake-Lauf mit COPT; die Fließlizenz wurde nicht zusätzlich belegt). Der heutige Marktlauf braucht
mit COPT 23 s (Benchmark); HiGHS ist sonst ≈ 10× langsamer, hier 24 s für B4b – das Problem ist ohne
Leitungen und Kirchhoff-Zeilen kleiner geworden.

Nicht gerechnet (nicht Teil dieses Auftrags): Netzlauf, Gegenhandel, Validierungswochen, Preise/Scores.

## Einbau (Orchestrator)

**`workshop/calibration.py`** – Schalter und Aufruf als letzter Schritt nach `ntc_border_limits`:

```python
# --- B4b (M5b): hourly flow-based market coupling, market run only (method_B4/METHOD.md section 2) ----
FLOWBASED = Path(__file__).with_name("flowbased.py")


def flowbased_domain(n: pypsa.Network) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location("workshop_flowbased", FLOWBASED)
    fb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fb)
    fb.prepare_flowbased(n)
```

`STEPS` um `"B4b": True` ergänzen (bzw. `False`, solange nur B4 läuft), und in `calibrate()` direkt nach
`ntc_border_limits(n)`:

```python
    if STEPS["B4b"] and variant == "market":
        if not STEPS["B4"]:
            raise ValueError("B4b needs B4 (method_B4/METHOD.md section 4)")
        flowbased_domain(n)
```

**`data/custom_extra_functionality.py`** – am Ende von `custom_extra_functionality`, nach
`add_ntc_limits`:

```python
    if "b4b" in n.meta and hasattr(n, "_backcast_fb") and variant == "market":
        import importlib.util

        path = Path(__file__).resolve().parents[1] / "workshop" / "flowbased.py"
        spec = importlib.util.spec_from_file_location("workshop_flowbased_hook", path)
        fb = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fb)
        fb.add_flowbased_constraints(n, snapshots)
        if snakemake is not None:
            fb.write_flowbased_domain(n, Path(snakemake.output[0]).parent / "flowbased_domain.nc")
```

**`config/config.backcast.yaml`** – `workshop/flowbased.py` in `backcast: calibration_data` aufnehmen, sonst
löst eine Änderung an `flowbased.py` keinen neuen Lauf aus (`solve_week` kennt die Datei nicht als Eingabe).
`n.meta["b4b"]` und das umgeschriebene `b4_ntc` werden mit `solved_market.nc` exportiert (JSON-fähig);
`n._backcast_fb` nicht.
