# Methodenblatt B4 (offizielle NTC) und B4b (stündliches Flow-based Market Coupling), Makro-Schritt AUTO

Festgelegt am 2026-12-11 gegen 14:05 UTC, **bevor irgendein Ergebnis von B4 oder B4b existiert**. Grundlage:
`AGENTS.md`, `workshop/plan/D_auftrag_autonom.md` (Abschnitte 0, 0d, 0f, Phase B),
`workshop/interchange/2026-12-11_autonomous-run/DECISIONS_GROUP.md` (G1, G3), `workshop/plan/M5_borders.md`
(Abschnitt „Adaptation after C2: trade limits in the market run only“), `workshop/plan/M5b_flowbased.md`,
`scripts/backcast/solve_week.py`, `scripts/cluster_network.py` (`copperplate_buses`),
`data/custom_extra_functionality.py`, `workshop/interchange/2026-12-11_ntc/` (`ntc_seasonal.csv`,
`ntc_vs_model.csv`, `NOTES.md`). Die Methode ändert sich danach nur bei einem Fehler (neu festlegen, Grund
ins Register, Regel 0.5).

Allgemein für beide Optionen:
- **Nur Marktlauf** (`variant == "market"`). Der Netzlauf bleibt unverändert: physikalische Leitungen mit
  `s_max_pu = 0.7`; er übernimmt die gehandelten Mengen über den Redispatch C2 (`apply_redispatch`:
  Generatoren außerhalb DE-LU, Links, die die Zone verlassen, und Speicher auf Marktfahrplan). Begründung:
  NTC und Flow-based-Domäne sind **Handels**grenzen, keine physikalischen Grenzwerte (M5_borders.md, nach C2).
  Das ist die eine gewollte Ausnahme von „alles in `calibrate()` gilt in beiden Läufen“.
- **Ersetzt** wird die Formel des ursprünglichen Auftrags für B4 (`s_max_pu = 0.7·min(1, NTC_min/Modell)`,
  Register A097, CH 0,0573): Gruppenentscheidung G3 legt eine Netto-Austauschgrenze **je Richtung** fest.
  Alle Leitungen behalten `s_max_pu = 0.7` in beiden Läufen.
- **Keine fitbaren Parameter** (Budget 0, Abschnitt 5). Nichts wird an Trainings- oder Validierungspreisen,
  an Flüssen oder an der Abregelung ausgerichtet.
- Nichts aus der Testwoche 15.–21. September 2025. Eingaben sind veröffentlichte Handelskapazitäten
  (vor der Auktion bekannt), Netzdaten, Last, Wetter (EE-Verfügbarkeit) und Kapazitäten des Modells.

Netz, wie es heute gebaut ist (geprüft an `results/de-backcast-2025/backcast/weeks/2025-06-23/solved_grid.nc`,
nur Topologie gelesen, keine Ergebnisse): 125 AC-Knoten (DE 100, FR 4, AT/CH/CZ/DK/NL/PL je 3, BE 2, LU 1),
221 Leitungen, alle `s_max_pu = 0.7`. Grenzüberschreitende AC-Leitungen von DE: AT 5, CH 2, CZ 2, DK 1, FR 2,
LU 1, NL 4, PL 2 (Ausrichtung bus0/bus1 gemischt). DC-Links: `relation/2505320-400-DC` DK1→DE (600 MW),
`relation/8193755-320-DC` BE→DE (1000 MW), `relation/8185420-320-DC` DK→NL (700 MW), alle `p_min_pu = −1`.

---

## 1. B4 – offizielle NTC als Netto-Austauschgrenze je Richtung (entschieden, G3)

### 1.1 Form
Für jede deutsche Grenze `X` mit veröffentlichtem NTC und jeden Snapshot `t` des gelösten Fensters
(Woche **und** Vorlauftage):

```
E_X(t) = Σ_{l ∈ Lines_X} σ_l · s_l(t)  +  Σ_{k ∈ Links_X} σ_k · p_k(t)
−NTC_X,import  ≤  E_X(t)  ≤  NTC_X,export
```

- `s_l` = Variable `Line-s` (Fluss bus0→bus1), `p_k` = Variable `Link-p` (Fluss bus0→bus1, `transmission_losses: 0`).
- `σ = +1`, wenn bus0 in DE liegt, `σ = −1`, wenn bus1 in DE liegt. Damit ist `E_X > 0` Export DE→X.
- Werte (`ntc_seasonal.csv`, Saison der Woche, Abschnitt 1.3):

| Grenze | NTC_export (DE→X) | NTC_import (X→DE) | Zweige im Modell | Quelle |
|---|---|---|---|---|
| CH | 1146 MW | 3867 MW | 2 AC-Leitungen | ElCom „ElCom in 2025: A brief overview“, S. 4 (Swissgrid, NTC-Jahresmittel 2025) |
| DK | 3500 MW | 3500 MW | 1 AC-Leitung + DC-Link DK1→DE | Energistyrelsen, „Danish electricity market implementation plan“, Sept. 2025, S. 38, Tab. 5 |

- Alle anderen Grenzen (AT, BE, CZ, FR, NL, PL; LU liegt in der Preiszone): **unverändert**, Leitungen
  `s_max_pu = 0.7`, kein zusätzlicher Constraint (`not_found` in D6; Ersatzregel „Grenze ohne Wert: 0,7“).
- Die einzelnen Leitungen der CH- und DK-Grenze behalten ihr eigenes Limit `0.7·s_nom`; der neue
  Constraint wirkt zusätzlich auf die Summe.

### 1.2 Technischer Weg (festgelegt): Constraint im Hook, Daten aus `calibrate()` über `n.meta`

**Gewählt:** linearer Constraint in `data/custom_extra_functionality.py`, Daten von `calibrate()` in
`n.meta["b4_ntc"]`.

Ablauf in `solve_week.py` (unverändert): `calibrate(n, variant)` → `drop_unused` → `merge_price_zone`
(nur Markt) → `n.optimize(extra_functionality=…)` → Hook → Export (mit `n.meta`).

1. **`calibrate()`**, neue Funktion `ntc_border_limits(n)`, aufgerufen nur wenn `STEPS["B4"]` und
   `variant == "market"`, als **letzter** Schritt von `calibrate()`:
   - liest `workshop/ntc_seasonal_2025.csv` (Kopie von `…/2026-12-11_ntc/ntc_seasonal.csv`, in
     `backcast: calibration_data` aufnehmen);
   - erkennt die Grenzzweige (Abschnitt 1.4) und schreibt
     ```
     n.meta["b4_ntc"] = {"season": "summer"|"winter",
                         "borders": {"CH": {"export_mw": 1146.0, "import_mw": 3867.0,
                                            "lines": {name: ±1, …}, "links": {name: ±1, …}},
                                     "DK": {…}}}
     ```
     (nur Zahlen, Strings und Listen: JSON-fähig, wird mit `solved_market.nc` exportiert und dokumentiert
     den Constraint im Ergebnis);
   - bricht mit Fehler ab, wenn eine NTC-Grenze keinen Zweig hat (technisches Versagen → Regel 0.6).
2. **Hook** `custom_extra_functionality`, **nach** den bestehenden Speicherschritten (die bleiben), neue
   Funktion `add_ntc_limits(n, snapshots)`: nur wenn `"b4_ntc" in n.meta` **und**
   `snakemake.wildcards.variant == "market"` (doppelte Sicherung). Je Grenze zwei Constraints
   `NTC-<X>-export` (`E_X ≤ NTC_export`) und `NTC-<X>-import` (`E_X ≥ −NTC_import`) über alle Snapshots,
   gebaut aus `m.variables["Line-s"].sel(name=…)` und `m.variables["Link-p"].sel(name=…)` mit
   Koeffizienten `σ` als `xr.DataArray` und `.sum("name")`. `fix_constraints_to_bounds` läuft vorher und
   berührt diese Zeilen nicht (mehrere Terme).

**Verworfen: Ersatz der Grenzleitungen durch Links mit asymmetrischem `p_min_pu`/`p_max_pu`.** Gründe:
- Ändert die Physik des Marktlaufs über die Handelsgrenze hinaus: Die beiden CH-Leitungen und die DK-Leitung
  sind Teil von Maschen (CH–FR, CH–AT, AT–DE …); als Links fiele die Kirchhoff-Bedingung für sie weg, die
  Ringflüsse über CH änderten sich. B4 soll nur die Summe begrenzen.
- Die Aufteilung eines Grenz-NTC auf mehrere Links wäre eine zusätzliche, nicht belegte Annahme (oder ein
  Sammel-Link je Grenze, der die Leitungen ersetzt – noch stärkerer Eingriff).
- Verträglichkeit wäre zwar gegeben (Links DE→X überleben `merge_price_zone`, weil `copperplate_buses` nur
  Zweige mit beiden Enden in DE-LU entfernt; im Netzlauf gibt es die neuen Link-Namen nicht, also hält
  `apply_redispatch` sie nicht fest und die physikalischen Leitungen bleiben), aber der Constraint-Weg
  erreicht dasselbe ohne Topologieänderung.

**Verträglichkeit des gewählten Wegs:**
- `merge_price_zone`: entfernt nur Zweige innerhalb DE-LU; die CH-/DK-Grenzleitungen und der DC-Link
  DK1→DE bleiben mit unveränderten Namen erhalten → die in `calibrate()` gespeicherten Namen gelten beim
  Lösen. `drop_unused` entfernt nur Links mit `p_nom == 0` (trifft die Grenzzweige nicht); der Hook prüft
  trotzdem, dass jeder Name vorhanden ist (sonst Fehler).
- Redispatch C2: Der Netzlauf bekommt keinen `b4_ntc`-Eintrag (eigenes `calibrate` mit `variant="grid"`),
  also keinen Constraint. Er übernimmt den Marktfahrplan: Generatoren in CH/DK fest, DC-Link DK1→DE fest
  (Link verlässt die Zone), Leitungen physikalisch mit 0,7. Weicht der physikalische Fluss über die
  CH-Leitungen vom Handel ab, greift Gegenhandel (`countertrade`) – genau die Prüfgröße unten.
- Zulässigkeit: `E_X = 0` ist immer erreichbar (Lastabwurf an jedem Knoten), also kann B4 das LP nicht
  unzulässig machen.

### 1.3 Saison
Monat des lokalen Montags der Woche (wie `week_monday` in `calibration.py`): Okt.–März → `winter`,
Apr.–Sep. → `summer` (gleiche Konvention wie D6/A085). Testwoche 15.–21.09. → `summer`. Die Werte sind in
beiden Saisons gleich (Jahreswerte, D6 A1); die Saisonwahl bleibt im Code, damit die Datei maßgeblich ist.

### 1.4 Erkennung der Grenzzweige
In `calibrate()` (vor `merge_price_zone`, also mit allen Knoten), mit `c = n.buses.country`:
- **Leitungen** `Lines_X`: `{c[bus0], c[bus1]} == {"DE", X}`.
- **Links** `Links_X`: gleiche Bedingung **und** `carrier == "DC"` (keine Sektor- oder Kupfer-Links;
  `copper`-Links entstehen erst in `merge_price_zone`).
- Nur `DE` zählt als deutsche Seite (NTC ist DE–X definiert); LU hat keine Zweige nach CH oder DK.
- Erwartet laut Topologie: CH 2 Leitungen, 0 Links; DK 1 Leitung + `relation/2505320-400-DC` (σ = −1,
  bus0 in DK). Abweichungen der Anzahl werden im NOTES berichtet, nicht korrigiert.

### 1.5 Berichten (nicht entscheiden)
Je gelöster Woche (Training immer, Validierung nach 0f/G3):
- **Prüfgröße Gegenhandel:** Summe `|p|` der Generatoren mit `carrier == "countertrade"` in
  `solved_grid.nc`, nur Wochenstunden (ohne Vorlauf), in TWh; Juni-Trainingswoche heute 1,4 TWh, Januar
  0,3 TWh (M5_borders.md). **Nicht danach tunen**: Der Wert wird berichtet, ändert keine Zahl.
- `E_CH(t)`, `E_DK(t)`: größte Verletzung (muss < 1 MW sein), Anteil der Stunden am Export- bzw. Importlimit.
- Lastabwurf (Markt und Netz), Energiebilanz DE in beiden Läufen, Zahl negativer Preisstunden, Netto-Export
  DE gesamt je Woche.
- Trainingsscores (Preis-MAE, Abregelung) nur notieren.

---

## 2. B4b – stündliches Flow-based Market Coupling im Marktlauf (Alternative zu B4, G3)

### 2.1 Idee
Der Marktlauf wird ein **zonales** Modell mit Flow-based-Domäne: jede Gebotszone ist eine Kupferplatte,
der Handel zwischen Zonen ist frei bis auf die Grenzen, die die Netto-Positionen über die zonale PTDF auf
kritischen Netzelementen (CNE) erzeugen. Die zonale PTDF entsteht je Stunde aus der **nodalen PTDF des
vollen Netzes** (Netzlauf-Topologie, alle 221 Leitungen) und stündlichen **GSK** aus EE-Verfügbarkeit und
Kapazität; die Last geht über den Referenzfluss `F0` ein. Kein zweiter Lösungsdurchgang, keine Änderung an
`solve_week.py` oder `rules/backcast.smk`: alles entsteht in `calibrate()` (Markt) und im Hook.
B4b **enthält** B4: Die NTC-Grenzen DE–CH und DE–DK bleiben aktiv (CH und DK sind nicht Teil der
Core-Region; M5b „CH and DK outside Core keep NTC“).

### 2.2 Zonen
- `Z = {DE-LU, AT, BE, CH, CZ, DK, FR, NL, PL}` (Zone = Land, LU → DE-LU). DK bleibt eine Zone (die
  Modellknoten sind nicht nach DK1/DK2 gekennzeichnet; Annahme).
- Core-Zonen: `Z_core = {DE-LU, AT, BE, CZ, FR, NL, PL}` (Core CCR; CH und DK nicht).

### 2.3 Nodale PTDF
- Netz in `calibrate()` **nach** allen anderen Kalibrierschritten und **vor** jeder Topologieänderung:
  `n.calculate_dependent_values()`, `n.determine_network_topology()`, je AC-Teilnetz
  `sub_network.calculate_PTDF()` (PyPSA 1.2.4, Reaktanzen `x_pu_eff`). Zusammengesetzt zu
  `PTDF_n[l, b]` (221 × 125, MW Fluss je MW Einspeisung an `b`, Entnahme am Slack des Teilnetzes;
  zwischen Teilnetzen 0).
- Die Wahl des Slack beeinflusst die Ergebnisse nicht, weil (a) `Σ_z NP_z(t) = 0` gilt und (b) `F0` aus
  einem je Zone ausgeglichenen Muster entsteht (2.6). Die Zahl der AC-Teilnetze wird berichtet; liegt eine
  Zone in mehreren Teilnetzen, wird das im NOTES vermerkt (keine Sonderbehandlung).

### 2.4 GSK (festgelegt: verfügbare Erzeugung, stündlich)
```
A_b(t)      = Σ_{g an b, carrier ≠ load shedding} p_nom_g · p_max_pu_g(t)
            + Σ_{s an b, carrier == hydro} p_nom_s · p_max_pu_s(t)
GSK_b,z(t)  = A_b(t) / Σ_{b' ∈ z} A_b'(t)          für b ∈ z, sonst 0
```
`A_b` = EE-Verfügbarkeit der Stunde (Wind nach M2/M2c-Korrektur, Solar, Laufwasser) + verfügbare
steuerbare Kapazität (alle übrigen Generatoren, Speicherwasser). Pumpspeicher (`PHS`) zählen nicht
(Wochenbilanz null). `Σ_b GSK_b,z = 1` je Zone und Stunde (Prüfung).

**Begründung der Wahl:**
- Eine Änderung der Netto-Position einer Zone wird im Modell von der Erzeugungsseite getragen (steuerbare
  Anlagen, Abregelung von EE, Speicher); die Last ist unelastisch. Eine reine Lastgewichtung würde die
  Antwort an Orte legen, die sich im Modell nicht bewegen.
- Die stündliche EE-Verfügbarkeit verlagert die Antwort in windreichen Stunden nach Norden und in
  Sonnenstunden in die Solarregionen – das ist der Mechanismus, mit dem Flow-based die deutschen Exporte
  bei hoher EE-Einspeisung begrenzt (M5_borders.md Ziel; G3: GSK „aus der stündlichen EE-Einspeisung und
  Last“). Die Last geht über `F0` ein (2.6), so werden beide in G3 genannten Reihen genutzt.
- Eine GSK aus dem Dispatch eines Basisfalls (M5b F1) bräuchte einen zweiten Lösungsdurchgang (Workflow-
  Änderung); die verfügbare Erzeugung ist vor der Auktion bekannt und für jede Woche gleich gebildet.
- Ersatz, falls `Σ A = 0` in einer Zone und Stunde (praktisch ausgeschlossen): Lastgewichtung dieser Stunde.

### 2.5 Zonale PTDF
```
PTDF_z[l, z, t] = Σ_{b ∈ z} PTDF_n[l, b] · GSK_b,z(t)
```
Prüfungen: Export DE-LU → FR erhöht den Fluss auf den DE–FR-Leitungen in Richtung FR; zone-to-zone-Werte
`PTDF_z[l,z_a,t] − PTDF_z[l,z_b,t]` sind slack-unabhängig.

### 2.6 Referenzfluss F0 (festgelegt: zonen-ausgeglichener Prognose-Basisfall)
`F0[l,t]` = Fluss bei Netto-Position null in jeder Zone, gebildet nur aus vorab bekannten Größen:
```
L_b(t)  = Last am Knoten (n.loads_t.p_set, nach Bus summiert)
R_b(t)  = EE-Verfügbarkeit (onwind, offwind-*, solar*, ror): Σ p_nom · p_max_pu(t)
C_b(t)  = A_b(t) − R_b(t)   (verfügbare steuerbare Kapazität)
je Zone z:  L_z, R_z, C_z = Summen über b ∈ z
  falls R_z ≥ L_z:  G0_b = R_b · L_z / R_z                       (EE anteilig abgeregelt)
  sonst:            G0_b = R_b + C_b · min(1, (L_z − R_z) / C_z)
                    Rest D_z = max(0, L_z − R_z − C_z) wird mit GSK verteilt: G0_b += GSK_b,z · D_z
P0_b(t) = G0_b(t) − L_b(t)          (Σ_{b∈z} P0_b = 0 je Zone)
F0[l,t] = Σ_b PTDF_n[l,b] · P0_b(t)
```
**Begründung:** `F0 = 0` würde die inneren Transite (Wind im Norden, Last im Süden) und Ringflüsse
ignorieren, die gerade bei hoher EE-Einspeisung die Domäne verkleinern. Der Basisfall aus einem NTC-
Marktergebnis (M5b F2) bräuchte einen zweiten Lauf je Woche (Workflow-Änderung, gemeinsamer Workflow). Der
zonen-ausgeglichene Basisfall entspricht in der Rolle dem D-2-Netzmodell der ÜNB (aus Prognosen gebildet),
nutzt nur Last, Wetter und Kapazitäten und ist für jede Woche, auch die Testwoche, zulässig.

### 2.7 Kritische Netzelemente (CNE)
- (a) **alle AC-Leitungen zwischen zwei Core-Zonen** (einschließlich LU–BE, LU–FR);
- (b) **innere Leitungen der Core-Zonen** mit `max_{z_a,z_b ∈ Z_core} |PTDF_z[l,z_a] − PTDF_z[l,z_b]| ≥ 5 %`,
  berechnet mit der GSK im **Mittel über das gelöste Fenster** (feste CNE-Liste je Woche, kein stündliches
  Umschalten). Schwelle 5 % wie in der Core-Methodik (M5b F3; Quelle: Core Day-Ahead-CCM, ACER-Entscheidung
  02/2019, Anhang I, Art. 5 – Fundstelle als Annahme A127 geführt, bis ein Daten-Subagent sie belegt).
- **Keine CNE:** Leitungen an CH- oder DK-Grenzen und in CH/DK; diese Grenzen begrenzt der Handel (2.8).

### 2.8 Modelländerung im Marktlauf (in `calibrate()`, nach 2.3–2.7)
1. Jede Nachbarzone (AT, BE, CH, CZ, DK, FR, NL, PL) wird mit `copperplate_buses` aus
   `scripts/cluster_network.py` zur Kupferplatte (je Zone eine Gruppe; DE-LU **nicht** – das macht
   anschließend `merge_price_zone` wie heute). Verträglich: `merge_price_zone` ruft `copperplate_buses`
   erneut nur mit der Gruppe DE+LU auf; die Kupfer-Links der Nachbarzonen verbinden dann Knoten
   verschiedener „Zonen“ und bleiben erhalten.
2. Alle **AC-Leitungen zwischen zwei Zonen** werden entfernt und je Zonenpaar durch **einen** Austausch-Link
   (`carrier = "fb_exchange"`, Name `fb_<z0>_<z1>`, Endknoten = bus0/bus1 der ersten Leitung des Paares,
   `p_min_pu = −1`) ersetzt:
   - Paar aus zwei Core-Zonen: `p_nom = inf` (nur die Domäne begrenzt);
   - Paar mit CH oder DK: `p_nom = 0.7 · Σ s_nom` der ersetzten Leitungen (heutiger Wert, „Grenze ohne
     NTC: 0,7“); für DE–CH und DE–DK zusätzlich die NTC-Grenze aus B4 (`n.meta["b4_ntc"]` listet dann
     `fb_DE-LU_CH` bzw. `fb_DE-LU_DK` + DC-Link statt der Leitungen).
3. DC-Links bleiben unverändert (`p_nom`, Name, Marktfahrplan im Netzlauf).
4. Domäne in `n._backcast_fb` (Python-Attribut, wird nicht exportiert; geprüft: PyPSA 1.2.4 erlaubt eigene
   Attribute) als `xarray.Dataset`: `ptdf_z (t, cne, zone)`, `ptdf_dc (cne, dclink)`, `ram_pos`, `ram_neg
   (t, cne)`, `f0`, `fmax`, Zuordnung Link → (z0, z1), Zone → Knoten, GSK. Kleine Kennzahlen (Zahl der CNE,
   FRM, minRAM, Teilnetze) zusätzlich in `n.meta["b4b"]`. Der Hook schreibt das Dataset zur Prüfung nach
   `<weeks>/<montag>/flowbased_domain.nc` (Verzeichnis von `snakemake.output[0]`, keine Snakemake-Ausgabe).

Der Netzlauf (`variant == "grid"`) macht nichts davon. `apply_redispatch` findet die Generatoren und
Speicher unter denselben Namen; `fb_*`-Links gibt es im Netzlauf nicht, sie werden also nicht festgehalten,
die physikalischen Leitungen bleiben (0,7) – gewollt.

### 2.9 RAM
```
Fmax_l    = s_nom_l · 0.7                         (dieselbe N-1-Ersatzgrenze wie im Netzlauf)
RAM⁺_l(t) = max( minRAM · Fmax_l , (1 − FRM) · Fmax_l − F0_l(t) )
RAM⁻_l(t) = max( minRAM · Fmax_l , (1 − FRM) · Fmax_l + F0_l(t) )
minRAM    = 0.70   (Verordnung (EU) 2019/943, Art. 16 Abs. 8: mindestens 70 % der Übertragungskapazität
                    unter Einhaltung der Betriebssicherheitsgrenzen für den zonenübergreifenden Handel)
FRM       = 0.10   (Zuverlässigkeitsmarge; M5b F6 (1) „common Core value“, als Annahme A126 geführt)
```
`Fmax` mit 0,7 statt `s_nom`: Das Modell hat keine Ausfallvarianten (CNEC = CNE + Contingency); die 0,7
stehen im ganzen Modell für die N-1-Reserve. Die 70 %-Untergrenze bedeutet, dass der Handel ein CNE über
`Fmax` hinaus belasten darf, wenn `F0` groß ist; die ÜNB decken das mit Redispatch – im Modell sichtbar als
Redispatch/Gegenhandel im Netzlauf.

### 2.10 Constraint (Hook)
Netto-Position `NP_z(t)` = Export der Zone über alle zonenübergreifenden Links (`fb_*` und DC):
`NP_z = Σ_k a_{z,k} · p_k`, `a = +1` falls bus0 von `k` in `z`, `−1` falls bus1 in `z`. Für jedes CNE `l` und
jede Stunde `t`:
```
−RAM⁻_l(t) ≤ Σ_{z∈Z} PTDF_z[l,z,t] · NP_z(t) + Σ_{k∈DC} (PTDF_n[l,b1_k] − PTDF_n[l,b0_k]) · p_k(t) ≤ RAM⁺_l(t)
```
Der erste Term enthält auch die DC-Exporte (Mehrerzeugung in `z0` nach GSK, Minderverbrauch in `z1` nach
GSK). Der zweite Term bildet den DC-Weg selbst ab: Entnahme aus dem AC-Netz am Konverterknoten `b0_k`,
Einspeisung an `b1_k` (entspricht dem „evolved flow-based“ für ALEGrO, M5b F7 (2); gilt hier für alle drei
DC-Links). Implementiert als ein Koeffizient je Link `k`, CNE `l` und Stunde `t`:
- Austausch-Link `fb_*` (Zonen `z0`→`z1`): `c[t,l,k] = PTDF_z[l,z0,t] − PTDF_z[l,z1,t]`;
- DC-Link (Knoten `b0`→`b1`, Zonen `z0`, `z1`): `c[t,l,k] = PTDF_z[l,z0,t] − PTDF_z[l,z1,t] + PTDF_n[l,b1] − PTDF_n[l,b0]`;

Constraint `(c · m.variables["Link-p"].sel(name=K)).sum("name")` ≤ `RAM⁺` bzw. ≥ `−RAM⁻`, Namen
`FB-cne-upper` / `FB-cne-lower`, Dimensionen (snapshot, cne). Herleitung der Vorzeichen: Ein Export `p` von
`z0` nach `z1` ist eine Einspeisung `+p` in `z0` und `−p` in `z1`; `PTDF[l,·]` ist der Fluss auf `l` je MW
Einspeisung (Entnahme am Slack), die Differenz ist slack-unabhängig.
Zonen außerhalb des Modells gibt es nicht (alle neun Zonen im Netz), daher kein externer Fluss außer `F0`.
Zulässigkeit: `p = 0` erfüllt den Constraint immer (`RAM ≥ 0.7·Fmax > 0`).

### 2.11 Rechenaufwand (Schätzung, nicht gemessen)
- PTDF 221 × 125 dicht: < 1 s. GSK, zonale PTDF (221 × 9 × 216 h ≈ 0,43 Mio. Werte), F0: Sekunden, < 50 MB.
- CNE: alle zonenübergreifenden Core-Leitungen (≈ 25) plus innere Leitungen über 5 % (geschätzt 30–120).
  Zeilen: ≤ 145 CNE × 216 h × 2 ≈ 63 000, je ≈ 15 Terme (≈ 12 Austausch-Links + 3 DC) → ≈ 1 Mio. Nicht-Null-
  Einträge. Dafür entfallen im Marktlauf die Leitungs-Variablen und Kirchhoff-Zeilen der Nachbarn.
- Erwartung: Marktlauf 1–3 × so lang wie heute, Speicher < 1 GB zusätzlich (Grenze 15 GB, AGENTS/BACKCAST).
  Netzlauf unverändert. Gemessene Zeiten (Snakemake-Benchmark) im NOTES berichten.

### 2.12 Berichten (nicht entscheiden)
- Prüfungen: `Σ GSK = 1`; Vorzeichen der zonalen PTDF (2.5); `RAM ≥ minRAM·Fmax`; Zahl der CNE (a)/(b);
  Zahl der Teilnetze; größte Verletzung des Constraints nach dem Lösen (< 1 MW).
- Anteil bindender CNE-Stunden, die zehn häufigsten bindenden CNE; Netto-Position DE-LU je Stunde gegen B4.
- Gegenhandel im Netzlauf (wie 1.5), Lastabwurf, Energiebilanz je Zone, negative Preisstunden.
- Laufzeit und Speicher des Marktlaufs.

---

## 3. Bewertungsprotokoll und Annahme-Regel

### 3.1 Regel wörtlich aus dem Auftrag (`D_auftrag_autonom.md`, 0d)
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

**Anpassung durch G1 (Gruppenentscheidung, Register A105):** Die Oktoberwoche entfällt; drei Wochen
(`2025-03-10`, `2025-05-12`, `2025-08-18`), **21 Validierungstage** statt 28. Sonst unverändert.

### 3.2 Anwendung auf B4/B4b
- **Reihenfolge (fest, wie G3):** (1) B4, (2) B4b. B4b hängt von B4 ab (enthält dessen CH-/DK-Grenzen),
  die Reihenfolge ist also auch technisch zwingend.
- **Einfachere Alternative bei Gleichstand: B4** (kein Topologieumbau, 4 Constraint-Familien statt einer
  Domäne je Stunde).
- B4 ist entschieden und läuft immer (Training); B4b wird nur auf dem B4-Stand zusätzlich umgesetzt
  (`STEPS["B4b"]`), beide Alternativen werden auf den drei Validierungswochen gelöst (je ein
  Snakemake-Aufruf, `-c4`; vorher den jeweils anderen Stand nicht mischen: Ergebnisordner nach jedem Lauf
  nach `val/B4/` bzw. `val/B4b/` kopieren).
- Metrik: je Validierungstag (Kalendertag Europe/Berlin, M-V-01/A096) MAE des stündlichen Day-Ahead-Preises
  DE-LU (Modell `price_model` aus `predictions.csv` gegen D8), `validate.py daily`.
- Entscheidung mechanisch mit
  ```
  pixi run python -I workshop/interchange/2026-12-11_autonomous-run/validation/validate.py compare \
      --step B4 --order <daily_B4.csv> <daily_B4b.csv> --simpler B4 --out <…/val/B4_compare.csv>
  ```
  Operationalisierung wie A090: `d = MAE_alt − MAE_best` je Tag, `SE = sd(d, ddof=1)/√21`; qualifiziert, wer
  die beste ist oder `mean(d) < 2·SE`; angenommen die erste qualifizierte in der Reihenfolge. Folge: B4b wird
  nur angenommen, wenn B4 signifikant schlechter ist als B4b.
- Weniger als 21 gültige Tage → Regel nicht anwendbar → Entscheidungs-Subagent (0b; Kriterien: AGENTS.md,
  Quelle/Physik, Validierungsfehler, weniger Parameter; nie Trainingsscores).
- **Nicht** entscheidend: Trainingsscores, Abregelung, Gegenhandel, Netto-Exporte, Laufzeit (alle nur berichtet).
- Technisches Versagen von B4b (Lösung bricht ab, unzulässig, Lastabwurf +1 GWh/Woche gegenüber B4,
  `backcast_all` scheitert) → B4b verworfen (Regel 0.6), B4 bleibt.

---

## 4. Reihenfolge in `calibrate()`
Bestehende Schritte unverändert (`relocate_offshore`, `apply_wind_curves`, B2, B2a, B3 …), dann **am Ende**:
1. `if STEPS["B4"] and variant == "market": ntc_border_limits(n)` (Zweige erkennen, `n.meta["b4_ntc"]`).
2. `if STEPS["B4b"] and variant == "market": flowbased_domain(n)` (2.3–2.9, dann 2.8 Topologie;
   aktualisiert `n.meta["b4_ntc"]` auf die `fb_*`-Links). `STEPS["B4b"]` ohne `STEPS["B4"]` → Fehler.
B4/B4b stehen am Ende, damit die Verfügbarkeiten (Wind M2/M2c, B5) und Kapazitäten (B3) aller früheren
Schritte in GSK und `F0` eingehen; spätere Schritte (B5–B9) werden **vor** diesem Block eingefügt.

## 5. Parameterbudget und Bereichsgrenzen
- **Fitbare Parameter: 0** (B4 und B4b). Es gibt keinen Bereich, an den ein Parameter laufen könnte.
- Feste Werte (nicht variiert, keine Sensitivität gegen Scores): NTC CH 1146/3867 MW, DK 3500/3500 MW
  (D6); `minRAM = 0.70` (EU 2019/943 Art. 16(8)); `FRM = 0.10` (Annahme); CNE-Schwelle 5 % (Annahme mit
  Quellenhinweis); `Fmax = 0.7·s_nom` (Modellkonvention); Link-Kapazität nicht-Core-Grenzen `0.7·Σ s_nom`.
- Würde ein fester Wert nachträglich geändert (z. B. deutscher Aktionsplanwert statt 70 %, M5b F4 (2)), ist
  das eine neue Option mit eigenem Methodenblatt, nicht Teil dieses Vergleichs.

## 6. Zeitreihen-Merkmale
- B4: keine (konstante Grenzen je Saison).
- B4b: stündliche GSK und `F0` (Fenster 1 h, keine Glättung, keine Verzögerung); CNE-Auswahl mit der GSK im
  Mittel über das ganze gelöste Fenster (Woche + 2 Vorlauftage). Alle Reihen (Last, `p_max_pu`) liegen vor
  dem Lösen vor; keine Marktergebnisse gehen ein.

## 7. Annahmen für das Register
`id, schritt, annahme, grund, quelle, wirkung` (`geprüft_durch` = Methoden-Subagent B4, `status` = angenommen,
außer vermerkt).

| id | schritt | annahme | grund | quelle | wirkung |
|---|---|---|---|---|---|
| A114 | B4 | NTC wirkt als Netto-Austauschgrenze je Richtung auf die Summe aller Grenzzweige (Leitungen + DC-Links) DE–CH und DE–DK, je Stunde; ersetzt die `s_max_pu`-Formel aus dem Auftrag (A097 → ersetzt) | Gruppenentscheidung G3 | DECISIONS_GROUP.md G3; dieses Blatt 1.1 | CH: Export ≤ 1146, Import ≤ 3867 MW statt symmetrisch 0,8 GW |
| A115 | B4/B4b | Nur Marktlauf; Netzlauf behält `s_max_pu = 0.7` und übernimmt den Handel über den Redispatch C2 | NTC/FB sind Handelsgrenzen, keine physikalischen Limits | M5_borders.md „Adaptation after C2“ | Gegenhandel im Netzlauf als Folge |
| A116 | B4 | Technischer Weg: Constraint im Hook `data/custom_extra_functionality.py`, Namen und Vorzeichen aus `calibrate()` über `n.meta["b4_ntc"]`; kein Ersatz durch Links | lässt Topologie und Kirchhoff im Marktlauf unverändert; verträglich mit `merge_price_zone` und C2 | dieses Blatt 1.2 | keine Änderung an `solve_week.py` |
| A117 | B4 | Grenzzweige: Leitungen mit Ländern {DE, X}, Links mit {DE, X} und `carrier == "DC"`; Vorzeichen +1 bei bus0 in DE | eindeutig aus `n.buses.country` | dieses Blatt 1.4; Topologie solved_grid.nc 2025-06-23 | CH 2 Leitungen; DK 1 Leitung + 1 DC-Link |
| A118 | B4 | Constraint auch in den Vorlauftagen | gleiche Marktregeln im ganzen Fenster | dieses Blatt 1.1 | Speicherstand am Wochenbeginn konsistent |
| A119 | B4 | Saison nach Monat des lokalen Montags (Okt.–März Winter); Werte in beiden Saisons gleich (Jahreswerte) | Konvention D6/A085; keine saisonalen Werte veröffentlicht | ntc/NOTES.md A1, A5 | keine |
| A120 | B4 | CH-Jahresmittel 2025 enthält September; als vor der Auktion veröffentlichte Handelskapazität zulässig | AGENTS.md erlaubt Handelsgrenzen der Auktion | ntc/NOTES.md A2; AGENTS.md | keine Nutzung beobachteter Ergebnisse |
| A121 | B4 | Richtungsablesung der ElCom-Karte (DE→CH 1146, CH→DE 3867) und DK symmetrisch 3500 werden übernommen | einzige Quellen innerhalb der Suchgrenze | ntc/NOTES.md A3, A4 | Asymmetrie CH; bei falscher Ablesung vertauschte Grenzen |
| A122 | B4/B4b | Gegenhandel (Juni heute 1,4 TWh) und Trainingsscores werden nur berichtet, entscheiden nichts und werden nicht getunt | Regel 0.4, AGENTS.md | D_auftrag_autonom.md 0.4; M5_borders.md | keine |
| A123 | B4b | Zonen = Länder, LU in DE-LU, DK eine Zone; Core = DE-LU, AT, BE, CZ, FR, NL, PL; CH/DK behalten NTC (DE-Grenzen) bzw. `0.7·Σ s_nom` (übrige Grenzen) | Modellknoten nicht nach DK1/DK2 gekennzeichnet; CH/DK nicht in Core | M5b; dieses Blatt 2.2, 2.8 | Zonenpreise statt nodaler Preise im Ausland |
| A124 | B4b | GSK = Anteil der verfügbaren Erzeugung (EE-Verfügbarkeit + steuerbare Kapazität · p_max_pu, Speicherwasser; ohne PHS, ohne Lastabwurf) je Zone und Stunde; Ersatz Lastgewichtung bei Σ = 0 | Last unelastisch; EE-Verfügbarkeit verschiebt die Antwort stündlich (G3); kein zweiter Lauf nötig | dieses Blatt 2.4; G3 | Form der zonalen PTDF |
| A125 | B4b | F0 aus zonen-ausgeglichenem Prognose-Basisfall (EE anteilig abgeregelt bzw. Restlast nach Kapazität verteilt, Rest per GSK) | F0 = 0 ignoriert innere Transite; NTC-Basisfall bräuchte Workflow-Änderung | dieses Blatt 2.6; M5b F2 | RAM je CNE und Stunde |
| A126 | B4b | FRM = 10 % von Fmax | M5b F6 (1), üblicher Core-Wert; keine Primärquelle innerhalb dieses Schritts | M5b_flowbased.md F6 | RAM um 0,1·Fmax kleiner, solange minRAM nicht greift |
| A127 | B4b | CNE = zonenübergreifende Core-Leitungen + innere Core-Leitungen mit max. zone-to-zone-PTDF ≥ 5 % (GSK-Fenstermittel, feste Liste je Woche); CH/DK-Leitungen keine CNE | Core-Auswahlregel (Core DA CCM, ACER-Entscheidung 02/2019, Anhang I, Art. 5; Fundstelle nicht geprüft) | M5b F3; dieses Blatt 2.7 | Zahl der Constraints, innere DE-Engpässe im Markt |
| A128 | B4b | Fmax = 0.7·s_nom (N-1-Ersatz des Modells); minRAM = 70 % von Fmax als Untergrenze beider Richtungen | EU 2019/943 Art. 16(8); keine Ausfallvarianten im Modell | dieses Blatt 2.9 | Handel kann CNE über Fmax belasten, wenn F0 groß ist |
| A129 | B4b | DC-Links mit Einspeisung an den Konverterknoten (nodale PTDF), nicht nach GSK; Kapazitäten unverändert | physikalisch genauer, „evolved FB“ (ALEGrO), ein Term mehr | M5b F7 (2); dieses Blatt 2.10 | Wirkung von ALEGrO und DK-Links auf CNE |
| A130 | B4b | Nachbarzonen werden in `calibrate()` mit `copperplate_buses` zur Kupferplatte, zonenübergreifende AC-Leitungen durch einen Austausch-Link je Zonenpaar ersetzt (Core-Paare unbegrenzt) | FB-Markt kennt keine Netzgrenzen innerhalb einer Zone und keine Kirchhoff-Bedingung zwischen Zonen | dieses Blatt 2.8; scripts/cluster_network.py | Marktlauf zonal; Netzlauf unverändert |
| A131 | B4b | Domäne als Python-Attribut `n._backcast_fb` an den Hook; Kopie nach `weeks/<montag>/flowbased_domain.nc` zur Prüfung | große Arrays gehören nicht in `n.meta` (JSON-Export) | dieses Blatt 2.8 | keine Workflow-Änderung |
| A132 | B4/B4b | Vergleich nach 0d auf 21 Validierungstagen (G1), Reihenfolge B4 → B4b, Gleichstand → B4 (einfacher) | Auftrag 0d, G1, G3 | dieses Blatt 3 | B4b nur bei signifikant kleinerem Preisfehler |
| A133 | B4/B4b | B4/B4b als letzter Block in `calibrate()`; spätere Schritte davor | GSK und F0 brauchen die endgültigen Verfügbarkeiten | dieses Blatt 4 | Reihenfolge im Code |

## Hinweis Orchestrator (Register-IDs)

Die hier vorgeschlagenen IDs A114–A133 waren beim Eintragen schon vergeben (Zusammenführung C1/C2). Sie
stehen im Register als **A120–A139** (gleiche Reihenfolge, ID + 6). A097 (s_max_pu-Formel) ist durch
A120 ersetzt.
