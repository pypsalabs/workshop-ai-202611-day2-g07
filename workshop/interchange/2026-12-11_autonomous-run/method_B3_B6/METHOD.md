# Methodenblatt B3 (Kostenstufen) und B6 (KWK-Mindestbetrieb), Makro-Schritt AUTO

Festgelegt am 2026-12-11 um etwa 11:40 UTC, **bevor ein Ergebnis von B3 oder B6 existiert**. Grundlage:
`workshop/plan/D_auftrag_autonom.md` (Abschnitte 0, 0d, 0f, Phase B), `workshop/plan/M4_1_costs.md`,
`workshop/plan/M4_availability_mustrun.md`, `workshop/calibration.py` (Stand ab5443b),
`resources/de-backcast-2025/powerplants.csv`. Die Methode ändert sich danach nur bei einem Fehler
(neu festlegen, Grund ins Register, Regel 0.5).

Allgemein für beide Schritte:
- Beide sind **entschiedene Schritte mit Alternativen**: Der Schritt läuft auf jeden Fall, die Regel (Abschnitt 3)
  wählt nur zwischen den Alternativen. Der Stand vor dem Schritt ist **keine** Alternative; seine
  Validierungswerte (falls vorhanden) werden nur berichtet.
- Beide gelten für **beide Läufe** (`grid` und `market`); `calibrate()` wendet sie unabhängig von `variant` an.
- Nur deutsche Generatoren (`n.generators.bus.map(n.buses.country) == "DE"`).
- **Keine fitbaren Parameter** (Parameterbudget 0, Abschnitt 4). Nichts wird an Trainings- oder
  Validierungspreisen ausgerichtet.
- Nichts aus der Testwoche 15.–21. September 2025. Die Eingaben (Anlagenliste, Kostendaten, Brennstoffpreise
  des Vormonats aus B2, Temperatur) sind Bestandsdaten, vor der Auktion bekannte Preise oder Wetter.

---

## 1. B3 – Kostenstufen (M4.1, Änderung 2)

### 1.1 Ziel und physikalische Form
Je Knoten fasst das Modell alle Anlagen eines Trägers zu einem Block mit einer Effizienz zusammen; das
Angebot steigt in großen Stufen (M1-Bericht §6). B3 teilt jeden deutschen Generator der Träger
`lignite`, `coal`, `CCGT` in Teilgeneratoren mit eigener Effizienz `η_k` und eigenen Grenzkosten:

```
marginal_cost_k = fuel_c(m) / η_k + VOM_c + CO2(m) · Intensität_c / η_k
```

mit genau der Funktion und den Daten aus B2 (Brennstoff- und CO2-Preis **des Vormonats** `m` der Woche;
Testwoche → August; fehlender Preis → Kostendatenbank `resources/de-backcast-2025/costs_2025_processed.csv`,
Spalten `fuel`, `VOM`, `CO2 intensity`). B3 ruft die B2-Kostenfunktion auf, es gibt keine zweite Kopie der
Konstanten. Ist B2 zurückgenommen worden, gelten die Werte der Kostendatenbank (B2-Ersatzregel).

`OCGT`, `oil`, `biomass` werden nicht aufgeteilt (Auftrag: Braunkohle, Steinkohle, GuD).

### 1.2 Eingangsdaten
| Was | Pfad | Verwendung |
|---|---|---|
| Anlagenliste | `resources/de-backcast-2025/powerplants.csv` | `Country`, `Fueltype`, `Technology`, `Capacity` (MW), `Efficiency`, `bus` |
| Kostendaten | `resources/de-backcast-2025/costs_2025_processed.csv` | Ersatz-Effizienz (`efficiency`: lignite 0.33, coal 0.356, CCGT 0.57), VOM, Intensität |
| Brennstoff/CO2 | Datei aus D3 / Konstanten aus B2 | über die B2-Funktion |
| Netz der Woche | `n` in `calibrate()` | `p_nom` je Knoten nach Flottenskalierung |

**Zuordnung Anlage → Träger:** `Fueltype == "Lignite"` → `lignite`; `Fueltype == "Hard Coal"` → `coal`;
`Fueltype == "Natural Gas"` und `Technology == "CCGT"` → `CCGT` (in `powerplants.csv` ist die Technologie
schon auf CCGT/OCGT abgebildet, `scripts/build_powerplants.py` Z. 132–137).

**Zuordnung Anlage → Knoten:** Spalte `bus` von `powerplants.csv`. Sie enthält bereits die geclusterten
Knotennamen (`DE0 85AC` …); geprüft am 2026-12-11: alle deutschen `bus`-Werte existieren als Busse im Netz
`resources/de-backcast-2025/networks/backcast_2025.nc`. Die Busmaps (`busmap_simplify_network.csv`,
`busmap_cluster_network.csv`) werden **nicht** gebraucht. Der Modellgenerator eines Knotens heißt
`f"{bus} {carrier}"` (z. B. `DE0 22AC lignite`).

**Anlagenmenge:** alle Zeilen von `powerplants.csv` des Trägers und Knotens (geprüft: keine deutsche Anlage
der drei Träger mit `DateOut < 2025`). Abweichungen zwischen Anlagenliste und Modell (z. B. durch den
Rückbaufilter in `add_electricity.py`) werden nicht korrigiert, weil nur **Anteile** übernommen werden (1.4).

### 1.3 Gemeinsame Bausteine beider Alternativen
- **Schwelle 50 MW** (`B3_MIN_UNIT_MW = 50`, aus dem Auftrag und `M4_1_costs.md`): Anlagen mit
  `Capacity ≥ 50` und gültiger Effizienz sind „große Anlagen“.
- **Gültige Effizienz:** `Efficiency` nicht leer und in `[0.25, 0.65]` (physikalischer Bereich für
  Kondensations- und GuD-Anlagen; Kostendatenbank CCGT 0.57, Anlagenliste DE 0.33–0.59). Werte außerhalb
  gelten als fehlend.
- **Sammelanlage („rest“)** je Knoten und Träger: alle Anlagen `< 50 MW` **plus** große Anlagen ohne gültige
  Effizienz. Effizienz der Sammelanlage = kapazitätsgewichtetes Mittel von `Efficiency`, fehlende Werte durch
  die Ersatz-Effizienz der Kostendatenbank ersetzt (genau wie `add_electricity.py` Z. 326,
  `efficiency.combine_first(efficiency_r)`). Ist die Sammelanlage leer, entfällt sie.
- **Knoten ohne große Anlage mit Effizienz** (nur Sammelanlage) und **Modellgeneratoren ohne Anlage in der
  Liste**: Generator **unverändert** (Ersatzregel „Ohne Anlagendaten: unverändert“). Seine Kosten bleiben die
  aus B2.
- **Anlagen in der Liste ohne Modellgenerator** am Knoten: ignoriert (gezählt und berichtet).

### 1.4 Kapazität: Anteile statt MW
Das Modell hat die Flotte national skaliert (`scripts/backcast/adjust_fleet.py`, z. B. Braunkohle
19,5 → 15,0 GW). Daher:

```
Anteil_k = Σ Capacity(Anlagen in Teil k) / Σ Capacity(alle Anlagen des Trägers am Knoten)
p_nom_k  = Anteil_k · p_nom(Modellgenerator des Knotens)
```

Damit bleibt `Σ_k p_nom_k = p_nom` je Knoten und Träger exakt (Prüfung: Abweichung < 1e-6 MW je Knoten und
national; sonst technischer Fehler). `p_nom_min = p_nom_max = p_nom_k`, `p_nom_extendable = False`.

### 1.5 Die Teilgeneratoren
Jeder Teil kopiert **alle** statischen Attribute des Modellgenerators (`bus`, `carrier`, `p_min_pu`,
`p_max_pu`, Rampen, `build_year`, `lifetime` …) und alle seine Spalten in `n.generators_t` (`p_max_pu`,
`p_min_pu`, `marginal_cost`, falls vorhanden); neu gesetzt werden nur `p_nom*`, `efficiency`, `marginal_cost`.
Danach wird der Modellgenerator mit `n.remove("Generator", name)` entfernt. Der `carrier` bleibt, damit B5, B6,
B7 und die Diagnose (nach `carrier` gruppiert, Phase A″) die Teile automatisch erfassen.

Namen: Alternative (1) `f"{gen} K1"`, `K2`, `K3`; Alternative (2) `f"{gen} u{idx}"` mit `idx` = Zeilenindex
in `powerplants.csv`; Sammelanlage beider Alternativen `f"{gen} rest"`.

### 1.6 Alternativen (feste Reihenfolge)

**(1) Drei Wirkungsgrad-Klassen je Knoten** (`B3_VARIANT = "classes"`)
- Klassengrenzen **national je Träger**: `q1, q2` = 1/3- und 2/3-Quantil (ungewichtet, `numpy.quantile`,
  lineare Interpolation) der Effizienzen aller deutschen großen Anlagen des Trägers mit gültiger Effizienz.
  Klasse K1: `η ≤ q1`, K2: `q1 < η ≤ q2`, K3: `η > q2`.
  Grund für nationale statt knotenweise Terzile: gleiche Klassen an allen Knoten, und Knoten mit weniger als
  drei Anlagen brauchen keinen Sonderfall (Bestand: Braunkohle 13 große Anlagen an 7 Knoten, davon 4 Knoten
  mit 1 Anlage; Steinkohle 30 an 21 Knoten; Gas bis 13 je Knoten).
- Je Knoten ein Teil je **nicht leerer** Klasse (1 bis 3 Teile) plus Sammelanlage. Effizienz eines
  Klassenteils = kapazitätsgewichtetes Mittel der Effizienzen seiner Anlagen am Knoten.
- Hat ein Träger national weniger als 3 große Anlagen mit gültiger Effizienz: keine Klassen, Träger
  unverändert (tritt nach Bestand nicht auf; Prüfung im Skript).

**(2) Eine Teilanlage je großer Anlage plus Sammelanlage** (`B3_VARIANT = "units"`)
- Je große Anlage mit gültiger Effizienz ein Teil mit ihrer eigenen Effizienz; Sammelanlage wie 1.3.
- Hinweis aus `M4_1_costs.md`: Die Liste enthält Standorte, nicht Blöcke (Neurath 4,2 GW mit einer
  Effizienz); (2) teilt deshalb nicht feiner als die Liste.

(1) und (2) unterscheiden sich nur an Knoten, an denen mehrere große Anlagen in dieselbe Klasse fallen.

### 1.7 Feste Werte
| Wert | Zahl | Quelle |
|---|---|---|
| Schwelle große Anlage | 50 MW | Auftrag Phase B, `M4_1_costs.md` |
| Gültige Effizienz | 0.25–0.65 | Physik (Kondensations-Dampf ≥ 0.25, GuD ≤ ~0.62); Bestand 0.33–0.59 |
| Ersatz-Effizienz | lignite 0.33, coal 0.356, CCGT 0.57 | `costs_2025_processed.csv`, Spalte `efficiency` |
| Terzile | 1/3, 2/3 | Auftrag („drei Wirkungsgrad-Klassen“) |
| Kosten | B2-Formel, Vormonat | Auftrag B2 |

### 1.8 Berichten (nicht entscheiden)
Anzahl Teile je Träger, Σ `p_nom` je Träger vor/nach (muss gleich sein), Spanne der Grenzkosten je Träger,
Kapazität der Sammelanlagen, ignorierte Anlagen; Preis-Angebotskurve (M1-Bericht §6) der Trainingswochen.

---

## 2. B6 – KWK-Mindestbetrieb (M4 4b)

### 2.1 Form
Für jeden deutschen Generator `g` eines Trägers `c` mit KWK-Anteil:

```
floor_g(t) = KWK_c · ML_c · W(t)
p_min_pu_g(t) = max( p_min_pu_g(t)_bisher , min( floor_g(t), p_max_pu_g(t) ) )
```

- `KWK_c` ∈ [0, 1]: KWK-Anteil der Kapazität des Trägers in DE.
- `ML_c`: technische Mindestlast als Anteil von `p_nom`.
- `W(t)` ∈ [0, 1]: Wärmefaktor (Alternativen 2.3).
- `p_max_pu_g(t)`: die Verfügbarkeit **nach B5**, als dichte Zeitreihe
  (`n.get_switchable_as_dense("Generator", "p_max_pu")`); damit ist `p_min_pu ≤ p_max_pu` in jeder Stunde.
- Ergebnis wird in `n.generators_t.p_min_pu` geschrieben (Zeitreihe, auch für Alternative (2)).
- Gilt in beiden Läufen (Mindestbetrieb ist physikalisch). Gilt für alle Teile aus B3 gleich (gleicher `carrier`).
- `max(…)` mit dem bisherigen Wert, damit spätere Böden (B7) und frühere sich nicht überschreiben.

Träger: alle, für die D5 einen KWK-Anteil liefert und die als deutscher Generator im Modell existieren
(erwartet `lignite`, `coal`, `CCGT`, `OCGT`, `biomass`; `waste`/`oil` nur, wenn D5 sie führt und ein
Modellgenerator existiert).

### 2.2 Eingangsdaten
| Was | Pfad | Ersatz |
|---|---|---|
| KWK-Anteil je Träger | `workshop/interchange/2026-12-11_heat-demand/plant_parameters.csv` (D5, Schema `group, item, quantity, value, low, high, unit, season, source, retrieved, status`) | D5-Ersatz `Σ Capacity(Set=="CHP") / Σ Capacity` je Träger aus `powerplants.csv`, Status `derived`, Vermerk „überschätzt“. **Fehlt er ganz: Träger auslassen** (Auftrag). |
| Mindestlast je Träger | dieselbe Datei (D5, Literatur) | `data/unit_commitment.csv`, Zeile `p_min_pu`: OCGT 0.2, CCGT 0.45, coal 0.38, lignite 0.5. Biomasse hat dort keinen Wert: ohne D5-Wert **Träger auslassen**. |
| Wärmeindex | `workshop/heat_index_2025.csv` (D4; stündlich UTC, 8760 h, normiert 0..1) | keiner: fehlt die Datei, ist B6 „ausgelassen“ (beide Alternativen brauchen sie). |

Lesen des Wärmeindex: erste Spalte als Zeitstempel (UTC, naiv), Wertespalte `heat_index`, falls vorhanden,
sonst die einzige numerische Spalte. Ausrichtung auf `n.snapshots` (UTC, einschließlich Lead-in-Tage) per
`reindex`; **fehlende Stunden sind ein technischer Fehler**, es wird nicht aufgefüllt. Werte außerhalb [0, 1]
ebenfalls Fehler. Gibt D5 saisonale KWK-Anteile oder Mindestlasten (`season`), wird der Wert der Saison
der Stunde genommen (Saisongrenzen 2.3), sonst der Jahreswert.

### 2.3 Alternativen für den Wärmefaktor (feste Reihenfolge)

**(1) Stündlicher Index** (`B6_HEAT_FACTOR = "index"`): `W(t) = heat_index(t)`.
Zeitreihen-Merkmal: der Index enthält bereits die Gebäudeträgheit aus D4 (Tagesmitteltemperatur
geometrisch geglättet über den Tag und die drei Vortage, Gewichte 1/0.5/0.25/0.125, also ein
**rückwärtsgerichtetes 4-Tage-Fenster**), den BDEW-Tagesgang (24 h) und eine Warmwasser-Grundlast (15 % der
Winterspitze). B6 fügt kein weiteres Fenster hinzu.

**(2) Konstanter Winter-/Sommerwert** (`B6_HEAT_FACTOR = "seasonal"`):
`W(t) = W_Winter` für Stunden in Oktober–März, `W(t) = W_Sommer` für April–September (Monat in UTC).
`W_Saison` = Mittel von `heat_index` über **alle Stunden 2025 der Saison** (Winter: Jan–Mär und Okt–Dez,
Sommer: Apr–Sep). Temperatur ist Wetter und für alle Wochen erlaubt (AGENTS.md); es fließt kein
Marktergebnis ein. Saisongrenzen wie in D6 (Winter Okt–März, Sommer Apr–Sep), damit alle Saisonregeln des
Laufs gleich sind. Eine Woche über eine Monatsgrenze wechselt stundenweise am Monatswechsel.
Zeitreihen-Merkmal: Saisonmittel (Fenster = 6 Monate, fest).

### 2.4 Feste Werte und Plausibilitätsbänder
| Wert | Band | Quelle / Grund |
|---|---|---|
| `KWK_c` | [0, 1] | Definition (Anteil) |
| `ML_c` | [0.15, 0.65] | Physik: Mindestlast > 0 und unter zwei Dritteln der Nennleistung; Referenz `data/unit_commitment.csv` 0.2–0.5 |
| `W(t)` | [0, 1] | Normierung in D4 |
| Saisongrenzen | Okt–März / Apr–Sep | D6-Konvention im Auftrag |

Ein Quellwert außerhalb seines Bandes wird **nicht** abgeschnitten oder ersetzt, um ein Ergebnis zu
verbessern: er gilt als Datenfehler, der Träger wird ausgelassen, Eintrag ins Register.

### 2.5 Berichten (nicht entscheiden)
Mittlerer Boden in GW je Träger und Woche, Stunden mit Kappung durch `p_max_pu`, Lastabwurf (Regel 0.6:
> 1 GWh/Woche mehr → technisches Versagen), negative Preisstunden, thermische Erzeugung bei Preis ≤ 0.

---

## 3. Bewertungsprotokoll und Annahme-Regel (beide Schritte)

### 3.1 Regel wörtlich aus dem Auftrag (0d)
> **Modellschritte (Phase B), Validierungswochen:** vier Wochen außerhalb von Training und Test, vorab
> fest: **10.–16. März, 12.–18. Mai, 18.–24. August, 20.–26. Oktober 2025** (Montage `2025-03-10`,
> `2025-05-12`, `2025-08-18`, `2025-10-20`). Beobachteter Day-Ahead-Preis DE-LU dieser Wochen (D8).
> Lösen über die Snakemake-Ziele `results/de-backcast-2025/backcast/weeks/<montag>/predictions.csv`;
> Vergleich mit einem eigenen Skript `validate.py`, **nicht** über `data/backcast/observed/` und nicht
> über die Config-Liste `weeks`.
> - **Entschiedene Schritte** laufen immer; ihre Validierungswerte werden nur berichtet.
> - **Wo Alternativen stehen** (in Phase B markiert): angenommen wird die erste Alternative in der
>   Reihenfolge, deren Preisfehler über die 28 Validierungstage (täglicher MAE, gepaart) nicht
>   signifikant größer ist als der der besten (mittlere Differenz < 2 Standardfehler); bei Gleichstand
>   die einfachere. Abregelung entscheidet nie (für diese Wochen nicht beobachtet).

### 3.2 Operationalisierung
1. **Metrik je Tag:** für Alternative `a` und Tag `i` (i = 1…28):
   `MAE_a,i = mean_h |price_model(h) − price_obs(h)|` über die Stunden `h` des Tages, EUR/MWh.
   Tag = Kalendertag in Europe/Berlin (wie `time_local` in `predictions.csv`), Montag bis Sonntag der Woche.
2. **Beste Alternative** `b` = kleinstes Mittel `mean_i MAE_a,i` über die 28 Tage.
3. **Gepaarte Differenz:** `d_a,i = MAE_a,i − MAE_b,i`; `d̄_a = mean_i d_a,i`;
   `SE_a = sd(d_a, ddof=1) / √28`.
4. **Qualifiziert** ist `a`, wenn `a = b` oder `d̄_a < 2 · SE_a` (strikt).
5. **Angenommen** wird die erste qualifizierte Alternative in der Reihenfolge (B3: (1) vor (2); B6: (1) vor (2)).
6. **Gleichstand** liegt vor, wenn die angenommene Alternative und eine andere qualifizierte identische
   Tagesfehler haben (`max_i |d_i| < 1e-6` EUR/MWh, also `SE = 0` und `d̄ = 0`). Dann gilt die **einfachere**:
   - **B3: (1) Klassen** ist einfacher (höchstens 4 Generatoren je Knoten statt bis zu 14; gleiche Reihenfolge).
   - **B6: (2) konstant** ist einfacher (zwei Zahlen statt einer 8760-h-Reihe). Das widerspricht der
     Reihenfolge nicht: die Reihenfolge entscheidet, solange die Ergebnisse sich unterscheiden; sind sie
     identisch, trägt die Zeitstruktur von (1) nichts bei, und die einfachere Form wird genommen.
   - Ist `d̄ > 0` bei `SE = 0` (konstant schlechter an jedem Tag), ist die Alternative nicht qualifiziert.
7. **Entscheidet nie:** Trainingsscores (`metrics.csv` der Wochen 2025-01-06, 2025-06-23), Abregelung, der
   stündliche Gesamt-MAE. Sie werden berichtet.
8. Greift die Regel nicht (z. B. weniger als 28 gültige Tage, weil eine Alternative technisch versagt):
   die versagende Alternative ist verworfen (Regel 0.6); bleibt keine, wird der Schritt zurückgenommen; sonst
   Entscheidungs-Subagent nach 0b.

### 3.3 Vorgabe für `validate.py`
Ort: `workshop/interchange/2026-12-11_autonomous-run/validation/validate.py`, Aufruf mit
`pixi run python -I <skript> …`.

- **Modus `daily`:** `validate.py daily --pred-root <ordner> --obs-dir workshop/interchange/2026-12-11_validation --label <name> --out <csv>`
  - Liest je Montag `M` ∈ {2025-03-10, 2025-05-12, 2025-08-18, 2025-10-20}
    `<pred-root>/<M>/predictions.csv`, Spalten `time_utc` (UTC, naiv) und **`price_model`** (Modellpreis
    = Grenzpreis der deutschen Zone im `market`-Lauf). Die Spalte `price_observed` dort wird **ignoriert**.
  - Liest `<obs-dir>/prices_<M>.csv`, Spalten `time_utc` (UTC, naiv) und `price_eur_mwh`.
  - Inner Join auf `time_utc`. Lokales Datum = `time_utc` → UTC → Europe/Berlin → Datum.
  - **Lead-in-Tage nicht werten:** nur Zeilen mit lokalem Datum in [M, M+6 Tage]; `predictions.csv` enthält
    bereits nur die 168 Stunden ab Montag 00:00 lokal, der Filter sichert das ab. Hinweis: die D8-Dateien
    beginnen Montag 00:00 **UTC**, `predictions.csv` Montag 00:00 **lokal**; der erste Montag hat deshalb
    nach dem Join 23 (März, Oktober) bzw. 22 (Mai, August) Stunden. Das ist für alle Alternativen gleich
    (gepaart) und wird nicht aufgefüllt.
  - Ein Tag mit weniger als 20 Stunden oder eine fehlende Woche: Fehler mit Meldung, keine Ausgabe.
  - Ausgabe: `week, day_local, n_hours, mae_eur_mwh, bias_eur_mwh` (28 Zeilen) plus eine Zusammenfassung je
    Woche (stündlicher MAE, Bias, Zahl negativer Stunden Modell/beobachtet) zum Berichten.
  - Sperre: Abbruch, wenn eine gelesene Zeit in 2025-09-15…2025-09-21 liegt oder ein Montag nicht in der
    festen Liste steht.
- **Modus `compare`:** `validate.py compare --step B3 --order <csv_alt1> <csv_alt2> --simpler <label> --out <csv>`
  rechnet 3.2 Schritte 2–6 und schreibt je Alternative `label, mean_daily_mae, d_mean, se, d_over_2se,
  qualifiziert, angenommen, grund`. `--simpler` = `classes` (B3) bzw. `seasonal` (B6).
- Keine Trainingswochen, keine Abregelung im Skript.

### 3.4 Alternativen nacheinander lösen
1. Schalter oben in `workshop/calibration.py`, mit Kommentar zu diesem Methodenblatt:
   `B3_VARIANT = "classes"  # "classes" (1) | "units" (2)` und
   `B6_HEAT_FACTOR = "index"  # "index" (1) | "seasonal" (2)`. Unbekannter Wert → `ValueError`.
2. Für jede Alternative in der Reihenfolge: Schalter setzen, **ein** Snakemake-Aufruf mit allen Wochen
   (Validierung + Training, die Trainingswochen nur zum Berichten):
   ```
   pixi run snakemake backcast_all \
     results/de-backcast-2025/backcast/weeks/2025-03-10/predictions.csv \
     results/de-backcast-2025/backcast/weeks/2025-05-12/predictions.csv \
     results/de-backcast-2025/backcast/weeks/2025-08-18/predictions.csv \
     results/de-backcast-2025/backcast/weeks/2025-10-20/predictions.csv \
     -c4 --configfile config/config.backcast.yaml [weitere Config-Dateien früherer Schritte]
   ```
   (Ziele vor `--configfile`.) Die Änderung von `calibration.py` löst die Neulösung aus.
3. **Vor** der nächsten Alternative die Ergebnisse wegkopieren:
   `results/de-backcast-2025/backcast/weeks/<montag>/{predictions.csv,metrics.csv,comparison.png}` (soweit
   vorhanden) nach `workshop/interchange/2026-12-11_autonomous-run/<B3|B6>_<label>/weeks/<montag>/`, sowie
   `metrics_summary.csv`. Netze (`solved_*.nc`) werden nicht kopiert.
4. `validate.py daily` je Alternative, dann `validate.py compare`. Danach Schalter auf die angenommene
   Alternative setzen und erneut lösen (nur Trainingswochen genügen für die Score-Zeile; die
   Validierungswerte der angenommenen Alternative stammen aus ihrem Kopie-Ordner), Diagnose, Review, Commit.
5. B6 startet vom angenommenen B3-Stand (plus B4, B5).

---

## 4. Parameterbudget und Bereichsgrenzen
- **Fitbare Parameter: 0** in B3 und B6. Alle Zahlen kommen aus Anlagenliste, Kostendaten, D3, D4, D5 oder
  aus dem Auftrag.
- Die Regel „Parameter an einer Bereichsgrenze → Option verwerfen“ greift daher nicht für Fits; ihr Gegenstück
  hier: ein Quellwert außerhalb seines Plausibilitätsbands (1.7, 2.4) ist ein Datenfehler (Anlage → Sammelanlage
  in B3; Träger auslassen in B6), Eintrag ins Register. Kein Wert wird nach Sicht auf Ergebnisse verändert.
- Die Annahme-Regel vergleicht zwei Alternativen mit je 0 Parametern; die Freiheitsgrade der Wahl sind 1 Bit
  je Schritt.

## 5. Zeitreihen-Merkmale
| Schritt | Merkmal | Fenster |
|---|---|---|
| B3 | keines (statisch) | — |
| B6 (1) | `heat_index(t)` aus D4: Tagesmittel 2-m-Temperatur, geometrisch geglättet (heute + 3 Vortage, 1/0.5/0.25/0.125), `max(0, 15 − T)`, BDEW-Tagesgang, Warmwasser 15 % | rückwärts 4 Tage + 24-h-Tagesform, stündlich UTC |
| B6 (2) | Saisonmittel des Index | Okt–März / Apr–Sep 2025 |

Keine zentrierten Fenster, kein Bezug auf Marktdaten.

## 6. Reihenfolge in `calibrate()`
`relocate_offshore` → `apply_wind_curves` → B1 → B2 (Kosten aller thermischen Generatoren) → **B3**
(Aufteilung, Kosten über die B2-Funktion) → B4 → B5 (`p_max_pu`) → **B6** (braucht `p_max_pu` nach B5) → B7
(`max` mit B6) → B8 → B9. B3 muss nach B2 stehen (sonst überschreibt B2 nichts, rechnet aber mit derselben
Formel; die Reihenfolge vermeidet doppelte Logik). B6 muss nach B5 stehen (Kappung).

## 7. Annahmen für das Register
`id, schritt, annahme, grund, quelle, wirkung`

```
M-B3-01,B3,"Anlage → Knoten über Spalte bus von resources/de-backcast-2025/powerplants.csv; Busmaps nicht nötig","bus enthält bereits geclusterte Knoten; alle deutschen Werte existieren im Netz (geprüft 2026-12-11)",powerplants.csv; backcast_2025.nc,Zuordnung der Teile
M-B3-02,B3,"Träger-Zuordnung: Lignite→lignite, Hard Coal→coal, Natural Gas+CCGT→CCGT","Technologie in powerplants.csv schon auf CCGT/OCGT abgebildet",scripts/build_powerplants.py Z.132–137,Anlagenmenge je Träger
M-B3-03,B3,"Große Anlage = Capacity ≥ 50 MW mit gültiger Effizienz","Schwelle aus dem Auftrag",D_auftrag_autonom.md Phase B; M4_1_costs.md,Zahl der Teile
M-B3-04,B3,"Gültige Effizienz 0.25–0.65; außerhalb = fehlend","physikalischer Bereich Dampf/GuD; Bestand 0.33–0.59",Physik; powerplants.csv,Anlagen mit Ausreißern in Sammelanlage
M-B3-05,B3,"Sammelanlage = Anlagen < 50 MW plus große Anlagen ohne Effizienz; Effizienz kapazitätsgewichtet, fehlende Werte = Kostendatenbank (lignite 0.33, coal 0.356, CCGT 0.57)","gleiche Ersatzregel wie add_electricity.py (combine_first)",scripts/add_electricity.py Z.326; costs_2025_processed.csv,Kosten der Sammelanlage
M-B3-06,B3,"p_nom der Teile = Anteil an der Listenkapazität am Knoten × p_nom des Modellgenerators","Flotte ist national skaliert; Summe je Knoten und Träger bleibt",scripts/backcast/adjust_fleet.py; Auftrag B3,Kapazität erhalten
M-B3-07,B3,"Terzil-Grenzen national je Träger (ungewichtet, Anlagen ≥ 50 MW mit Effizienz); je Knoten nur nicht leere Klassen","gleiche Klassen überall; Knoten mit < 3 Anlagen ohne Sonderfall",Methodenblatt B3,Zahl der Teile in (1)
M-B3-08,B3,"Knoten ohne große Anlage mit Effizienz oder ohne Anlage in der Liste: Generator unverändert","Ersatzregel 'Ohne Anlagendaten: unverändert'",D_auftrag_autonom.md Phase B,kleine Knoten bleiben ein Block
M-B3-09,B3,"Teile erben alle Attribute und Zeitreihen des Modellgenerators, carrier bleibt","B5–B7 und Diagnose wirken nach carrier",Methodenblatt,Konsistenz
M-B3-10,B3,"Kosten der Teile mit der B2-Funktion (Vormonatspreise; Testwoche → August); ohne B2: Kostendatenbank","Auftrag: Kosten wie B2",D_auftrag_autonom.md B2/B3,Grenzkosten
M-B3-11,B3,"Einfachere Alternative = (1) Klassen","weniger Generatoren je Knoten",Methodenblatt 3.2,nur bei Gleichstand
M-B6-01,B6,"p_min_pu(t) = max(bisher, min(KWK_c · ML_c · W(t), p_max_pu nach B5)), beide Läufe, nur DE","Formel aus Auftrag; Kappung hält das LP zulässig",D_auftrag_autonom.md B6; M4_availability_mustrun.md 4b,Boden thermischer Erzeugung
M-B6-02,B6,"KWK-Anteil aus D5; Ersatz Set=='CHP'-Anteil aus powerplants.csv (überschätzt); fehlt er: Träger auslassen","Auftrag D5/B6",plant_parameters.csv; powerplants.csv,Höhe des Bodens
M-B6-03,B6,"Mindestlast aus D5; Ersatz data/unit_commitment.csv p_min_pu (OCGT 0.2, CCGT 0.45, coal 0.38, lignite 0.5); Biomasse ohne D5-Wert auslassen","Auftrag D5",data/unit_commitment.csv,Höhe des Bodens
M-B6-04,B6,"Plausibilitätsbänder KWK [0,1], Mindestlast [0.15,0.65], W [0,1]; außerhalb = Datenfehler, Träger auslassen","Physik; keine Korrektur nach Ergebnis",Methodenblatt 2.4,Schutz gegen Datenfehler
M-B6-05,B6,"Saisongrenzen Winter Okt–März, Sommer Apr–Sep (Monat UTC)","gleiche Konvention wie D6",D_auftrag_autonom.md D6,Alternative (2)
M-B6-06,B6,"Saisonmittel des Wärmeindex über alle Stunden 2025 der Saison, einschließlich September","Temperatur ist Wetter, für alle Wochen erlaubt; kein Marktergebnis",AGENTS.md,Alternative (2)
M-B6-07,B6,"Wärmeindex auf Snapshots ausgerichtet ohne Auffüllen; fehlende Stunden = technischer Fehler; fehlende Datei = B6 ausgelassen","keine erfundenen Werte",D_auftrag_autonom.md 0.3,Durchführbarkeit
M-B6-08,B6,"Gleicher Boden-Anteil für alle B3-Teile eines Trägers","KWK-Anteil ist je Träger, nicht je Anlage, gegeben",Auftrag B6,Verteilung des Bodens
M-B6-09,B6,"Einfachere Alternative = (2) konstant; greift nur bei identischen Tagesfehlern","zwei Zahlen statt 8760-h-Reihe; Reihenfolge entscheidet sonst",Methodenblatt 3.2,nur bei Gleichstand
M-V-01,B3/B6,"Tag = Kalendertag Europe/Berlin, Montag–Sonntag; Join auf time_utc mit D8; erster Montag hat 22–23 Stunden","D8 beginnt Montag 00:00 UTC, predictions.csv Montag 00:00 lokal; gepaart für alle Alternativen gleich",predictions.csv; prices_<montag>.csv,Metrik
M-V-02,B3/B6,"Annahme: erste Alternative mit d̄ < 2·SE (SE = sd(ddof=1)/√28) gegen die beste; beste qualifiziert immer; Gleichstand = identische Tagesfehler","Operationalisierung von 0d",D_auftrag_autonom.md 0d,Wahl
M-V-03,B3/B6,"Tag mit < 20 Stunden oder fehlende Woche = Fehler, keine Entscheidung","Regel braucht 28 vergleichbare Tage",Methodenblatt 3.3,Robustheit
M-V-04,B3/B6,"Der Stand vor dem Schritt ist keine Alternative; nur berichtet","Schritte sind entschieden",D_auftrag_autonom.md 0d,Wahl
M-V-05,B3/B6,"Alternativen in B3/B6 mit dem Wind von M2.3 entschieden; mit M2c-Wind könnte die Wahl anders ausfallen","Zeitplan 0f",A002,Vermerk
```
