# Makro-Schritt AUTO: M2-Reparatur (M2c), Daten und die entschiedenen Modellschritte, autonom

**Dieser Auftrag läuft ohne Rückfragen und ohne Abstimmung.** Alle Entscheidungen sind vorab getroffen
oder werden nach einer vorab festgelegten Regel getroffen. Greift eine Regel nicht, entscheidet ein
Entscheidungs-Subagent nach festen Kriterien. Was auch dann nicht geht, wird ausgelassen, begründet
und dokumentiert. **Ergebnisse werden selbstständig in sinnvollen Schritten committet und gepusht**
(Abschnitt 0e). **Zielgröße: etwa 1,5 Stunden** (weiche Vorgabe, Abschnitt 0f); dafür laufen Stränge parallel in
Subagenten, und die Datendownloads sind eingeschränkt. Am Ende steht ein Bericht, keine Frage.

Startzeile für den Chat: siehe Abschnitt „Startprompt“ am Ende dieser Datei.

## Umfang

| Phase | Inhalt |
|---|---|
| **A** | M2-Reparatur nach `M2c_wind_timeseries.md` (Wind aus der Wetter-Zeitreihe, Optionen S0–S7), erweitert um Zeitreihen-Merkmale (S8) |
| **A′** | Datenrecherche für M4, M5, M3 und Validierungspreise (D3–D8), parallel zu A durch Daten-Subagenten |
| **A″** | M1-Reparatur, falls die Diagnose die neue Modellstruktur nicht kennt |
| **B** | Entschiedene Modellschritte: M3b, M4.1, M5 (ohne Exportgrenze), Rest von M4, M3a/3b |

**Nicht** Teil: M6 (Einsatzplanung, ändert den gemeinsamen Workflow), die Exportgrenze aus M5, die
Optionen A und B aus `OPTIONS.md` von M2 (A nicht gewählt; B ersetzt durch M2c), M7 (Abgabe).

**Vorab entschieden:** M2c läuft **statt** Option B (Entscheidung (a) in M2c): Die Nachbarn bleiben
unverändert, und es gibt keinen Neubau der Profile. Die Onshore-Glättung ist keine eigene Änderung,
sie wird höchstens als Vergleich in S6 mitgeführt.

## 0. Feste Regeln

1. **Keine Rückfragen.** Unklarheit → Regel dieses Auftrags, sonst Entscheidungs-Subagent (0b),
   Ergebnis ins Annahmen-Register (0c), weiter.
2. **Testwoche tabu:** nichts Beobachtetes von 15.–21. September 2025 abrufen oder öffnen (Preise,
   Flüsse, Erzeugung, Abregelung, Aggregate, die diese Tage enthalten). Jedes Abrufskript sperrt
   September 2025. Erlaubt: Wetter, Kapazitäten, veröffentlichte Grenzen, Tarifregeln, Prognosen;
   Brennstoff- und CO2-Preise nur, wie sie vor der Auktion bekannt waren (B2).
3. **Keine Zahl erfinden.** Jede Zahl hat eine Quelle (URL oder Dokument mit Seite/Tabelle) und ein
   Abrufdatum, oder sie ist eine dokumentierte Annahme (0c). Ohne beides: `status = not_found`.
4. **Nie an den Trainingswochen ausrichten.** Trainingsscores werden notiert, entscheiden aber nichts.
   Optionen werden nur nach der vorab festgelegten Regel entschieden (0d).
5. **Methode vor Ergebnis:** Für jede Optionsgruppe legt der Methoden-Subagent Formeln, Parameter,
   plausible Bereiche, Reihenfolge und Annahme-Regel fest; das Methodenblatt wird **committet und
   gepusht, bevor** das erste Ergebnis berechnet ist. Danach ändert sich die Methode nur bei einem
   Fehler (neu festlegen, Grund ins Register).
6. **Zurückgenommen wird ein entschiedener Schritt nur bei technischem Versagen** (Lösung bricht ab,
   unzulässig, Lastabwurf steigt um mehr als 1 GWh pro Woche, `backcast_all` scheitert): `git checkout`
   der geänderten Dateien, Ursache dokumentieren, nächster Schritt.
7. **Ein Modellschritt = eine Änderung:** umsetzen, `pixi run snakemake backcast_all -c4 --configfile
   config/config.backcast.yaml` (plus jede Konfigurationsdatei, die ein früherer Schritt angelegt hat),
   Validierungswochen nur an den Punkten aus 0f, Diagnose (A″), Review (im Fluss, 0f), Dokumentation, eine Zeile in der Punktetabelle in
   `workshop/plan/README.md`, Commit und Push (0e).
8. **Rohdaten** in `raw/` (git-ignoriert), Auswertung mit `pixi run python -I <skript> <pfade>`;
   höchstens ein Subagent liest gleichzeitig die 7-GB-Wetterdatei (Speichergrenze 15 GB).
9. **Grafiken** im Workshop-Stil (`.claude/skills/plot-style/SKILL.md`, `workshop/plotstyle/`).

## 0b. Subagenten

Die Rollen sind als Claude-Code-Subagenten unter `.claude/agents/` definiert (im Repository, mit den
festen Regeln im eigenen Systemprompt); der Orchestrator ruft sie über das Agent-Tool mit
`subagent_type` = `daten-recherche`, `methode`, `option-bewertung`, `entscheidung`, `dokumentation`,
`review` auf, im Hintergrund, wo parallel gearbeitet wird. `AGENTS.md` („ein Agent zur Zeit in diesem
Arbeitsbereich“) gilt für Chats: Es läuft **ein** Orchestrator-Chat; seine Subagenten sind Teil davon.
Kein zweiter Chat in diesem Arbeitsbereich, solange AUTO läuft.

Der Orchestrator (Hauptchat) hält Plan, Regeln, Git und `calibrate()`. Subagenten bekommen genau ihren
Teil, Abschnitt 0 und ihren Zielordner; sie schreiben nur dort und **committen nie**. Frische Agenten
(kein Fork) für Methode, Entscheidung und Review, damit sie nicht die Sicht des Orchestrators übernehmen.

| Rolle | Wann | Aufgabe | Liefert |
|---|---|---|---|
| **Daten** (`daten-recherche`) | Start von A (D1, D2 aus M2c) und A′ (D3–D8), parallel | Quellen suchen, abrufen, prüfen, im Parameter-Schema ablegen | Dateien, Quellen, Lücken |
| **Methode** (`methode`) | vor jeder Optionsgruppe (M2c S0–S8, B3, B6) | Formeln, Parameter mit plausiblen Bereichen, Reihenfolge der Optionen, Annahme-Regel, Merkmale; als `METHOD.md` im Zielordner | Methodenblatt |
| **Option** (`option-bewertung`) | je Option oder Variante, parallel wo unabhängig | Option hinter ihrem Schalter umsetzen, nach Protokoll bewerten; **entscheidet nichts** | Tabelle, Grafik, ein Absatz Lesart |
| **Entscheidung** (`entscheidung`) | nur wenn die Regel nicht entscheidet | Wahl nach Kriterien: 1. AGENTS.md, 2. Quelle/Physik, 3. Fehler außerhalb der Stichprobe bzw. Validierungswochen, 4. weniger Parameter; nie Trainingsscores | Wahl + 3–5 Sätze (wörtlich ins Register) |
| **Dokumentation** (`dokumentation`) | nach jedem Schritt und am Ende | NOTES.md des Schritts, Annahmen-Register, Punktetabelle, Gesamtbericht; nur aus den Dateien, keine Zahl ohne Datei | Texte |
| **Review** (`review`) | nach jedem angenommenen Schritt, vor dem Commit | bekommt `git diff`, NOTES.md, Methodenblatt und Abschnitt 0, nicht die Einschätzung des Orchestrators; prüft: September-Daten? Scores oder Abregelung für Entscheidungen genutzt? jede Woche 2025, nur Deutschland wo gemeint, beide Läufe? Einheiten, UTC, Vorzeichen? `calibration_data` vollständig? Zahlen in NOTES = Dateien? Annahmen im Register? | Befunde mit Schwere; kritische werden behoben (eine Runde) |

## 0c. Annahmen-Register

Eine Datei für den ganzen Lauf: `workshop/interchange/<datum>_autonomous-run/assumptions.csv` mit
`id, schritt, annahme, grund, quelle, wirkung, geprüft_durch, status` (`angenommen`, `getestet`,
`verworfen`). Jede Annahme kommt hinein, auch kleine: Umrechnungsfaktoren, Heizwerte, Saisongrenzen,
Ersatzwerte, Zuordnungen (Knoten → See, Anlage → Knoten), Wahl eines Subagenten. Der
Dokumentations-Subagent hält es aktuell; der Review-Subagent prüft, dass neue Annahmen eingetragen sind.
Das Register wird mit jedem Commit mitgeführt.

## 0d. Optionen vergleichen: Reihenfolge und Annahme-Regel

Optionen stehen in fester Reihenfolge; jede startet vom letzten angenommenen Stand.
- **Wind (Phase A):** Protokoll und Regel aus M2c (Kreuzvalidierung Monat für Monat gegen die Prognose,
  11 Falten; angenommen nur bei signifikant kleinerem stündlichem RMSE, windreiche Stunden höchstens
  2 % schlechter, August/Oktober nicht schlechter).
- **Modellschritte (Phase B), Validierungswochen:** vier Wochen außerhalb von Training und Test, vorab
  fest: **10.–16. März, 12.–18. Mai, 18.–24. August, 20.–26. Oktober 2025** (Montage `2025-03-10`,
  `2025-05-12`, `2025-08-18`, `2025-10-20`). Beobachteter Day-Ahead-Preis DE-LU dieser Wochen (D8).
  Lösen über die Snakemake-Ziele `results/de-backcast-2025/backcast/weeks/<montag>/predictions.csv`;
  Vergleich mit einem eigenen Skript `validate.py`, **nicht** über `data/backcast/observed/` und nicht
  über die Config-Liste `weeks`.
  - **Entschiedene Schritte** laufen immer; ihre Validierungswerte werden nur berichtet.
  - **Wo Alternativen stehen** (in Phase B markiert): angenommen wird die erste Alternative in der
    Reihenfolge, deren Preisfehler über die 28 Validierungstage (täglicher MAE, gepaart) nicht
    signifikant größer ist als der der besten (mittlere Differenz < 2 Standardfehler); bei Gleichstand
    die einfachere. Abregelung entscheidet nie (für diese Wochen nicht beobachtet).

## 0e. Commits und Pushes in sinnvollen Schritten

Der Orchestrator committet und pusht **selbstständig**, sobald eine Einheit fertig und geprüft ist,
nicht erst am Ende. Vor jedem Push `git pull --rebase --autostash`; nie force-pushen; nur eigene
Pfade mit `git add <pfade>`; Nachrichten sagen, was sich geändert hat und warum, und enden mit der
Attributionszeile aus den Systemhinweisen.

| Einheit | Inhalt des Commits | Wann |
|---|---|---|
| Methodenblatt | `METHOD.md` einer Optionsgruppe | vor dem ersten Ergebnis |
| Datenordner | Skripte, CSVs, NOTES.md eines Daten-Subagenten (ohne `raw/`) | nach Prüfung durch den Orchestrator |
| Option bewertet | Bewertungstabellen und Grafiken einer Option, auch einer **verworfenen** (mit Entscheidung) | nach der Entscheidung nach Regel |
| Modellschritt | Code, Datendatei, `calibration_data`, Diagnose-Ordner, Score-Zeile, NOTES.md, Register | nach Review, nach erfolgreichem Lauf |
| M1-Reparatur | Werkzeugänderung | nach Review |
| Abschluss | Gesamtbericht, Register, Status im README | am Ende |

Schlägt ein Push fehl (Konflikt), wird der Konflikt aufgelöst, ohne fremde Änderungen zu verwerfen; ist
das nicht eindeutig möglich, wird lokal committet, weitergearbeitet und der Konflikt im Schlussbericht
genannt. Nie einen halb fertigen Modellschritt pushen (Lauf gescheitert, Review offen).


## 0f. Zeitplan (Ziel ≈ 90 Minuten, weich), parallele Stränge, eingeschränkte Downloads

Der Orchestrator startet die Subagenten selbst (Agent-Tool, im Hintergrund) und arbeitet parallel
weiter. Drei Stränge laufen gleichzeitig; nur Strang M ändert `calibration.py` und startet Modellläufe.

| Strang | Wer | Inhalt | Zeitfenster |
|---|---|---|---|
| **D – Daten** | bis zu 4 Daten-Subagenten parallel | D1 (Wetter-Auszug), D2-kurz, D3, D4, D5, D6, D7, D8 (gebündelt, siehe unten) | Ziel Minute 0–30 |
| **W – Wind (M2c)** | Methoden-Subagent, dann Options-Subagenten parallel | nur Rechnungen außerhalb des Modells (Anpassung + Kreuzvalidierung); kein `backcast_all` bis zur Übernahme | Minute 5–60 |
| **M – Modell (Phase B)** | Orchestrator | B1 sofort (braucht keine Daten), dann B2 … B9, sobald die jeweiligen Daten da sind | Minute 5–75 |
| **Übernahme Wind** | Orchestrator | das angenommene M2c-Ergebnis als **eine** Modelländerung am Ende von Strang M | Minute 60–75 |
| **Abschluss** | Dokumentations-Subagent + Orchestrator | Register, NOTES, BERICHT.md, Status, letzter Push | Minute 75–90 |

**Zeitregeln (weich):**
- Die 90 Minuten und die Zeitfenster sind **Zielgrößen**, keine harten Grenzen. Sie dienen der Planung:
  Umfang und Parallelität sind so gewählt, dass das Ziel erreichbar ist.
- Wird ein Zielfenster überschritten, wird nichts abgebrochen. Der Orchestrator priorisiert dann:
  (1) begonnene Einheiten sauber abschließen (Lauf, Review, Commit, Push), (2) die weiteren Schritte in
  der festen Reihenfolge, wichtigste zuerst, (3) den Abschluss (Register, NOTES, BERICHT.md) **immer**
  ausführen.
- Läuft der Auftrag deutlich über das Ziel, darf der Orchestrator Optionen am Ende der Reihenfolge
  (Wind: S3, S4, S8.2, S8.3; Modell: B9) auslassen; jede Auslassung mit „ausgelassen (Zeit)“ und Grund.
- Subagenten bekommen ihr Zielfenster mit. Sie liefern zum Zielzeitpunkt einen Zwischenstand und
  arbeiten nur weiter, wenn der Orchestrator es für den Fortschritt braucht.
- Ein Daten-Subagent sucht je Größe höchstens 3 Quellen; danach Ersatzregel oder `not_found`.
- Im Schlussbericht steht die tatsächliche Dauer je Strang neben dem Ziel.

**Reihenfolge von Wind und Modellschritten:** Damit W und M nicht aufeinander warten, laufen B1–B9 mit
dem Wind von M2.3; das M2c-Ergebnis wird am Ende als eigener Schritt übernommen (eigene Score-Zeile,
eigene Validierung). Das steht als Annahme im Register (B-Schritte sind entschieden und hängen nicht von
Scores ab; nur die Alternativen in B3/B6 könnten sich mit anderem Wind anders entscheiden — vermerken).

**Review im Fluss:** Nach einem erfolgreichen Lauf committet der Orchestrator lokal und startet den
Review-Subagenten im Hintergrund; währenddessen geht es mit dem nächsten Schritt weiter. Gepusht wird
ein Schritt erst, wenn sein Review zurück ist; kritische Befunde werden als eigener Folge-Commit behoben.

**Validierungswochen sparsam:** gelöst nur (1) einmal zu Beginn mit dem Ausgangsstand, (2) bei den
Alternativen in B3 und B6, (3) einmal nach B9, (4) nach der Wind-Übernahme. Bei allen anderen Schritten
nur die beiden Trainingswochen. Alle Wochen eines Laufs in einem Snakemake-Aufruf (`-c4`).

**Eingeschränkte Downloads (erlaubt, um den Zeitrahmen zu halten):**
- *D1 Wetter-Auszug:* nur die Variablen `wnd100m`, `wnd_shear_exp`, `wnd_azimuth`, `temperature`, nur
  der Ausschnitt um Deutschland und die deutschen Seegebiete (etwa 5,5–15,5 °O, 47–55,8 °N), nur 2025 ohne
  September, nur Knoten-Mittel (keine Zellreihen); ein Lesedurchgang in Zeitblöcken.
- *D2-kurz:* Nabenhöhe, Nennwindgeschwindigkeit und spezifische Leistung der Flotte nur aus dem
  vorhandenen WindGuard-Bericht (`../2026-12-11_wind-fit/raw/`) und höchstens einer weiteren Quelle;
  Literaturwerte für Verfügbarkeit, elektrische Verluste und Wake-Verluste je eine Quelle. **Kein**
  Global Wind Atlas, **keine** Prognosen je Regelzone.
- *D3–D7:* je Größe höchstens 3 Quellen, eine Datei je Quelle (World-Bank-Monatstabelle einmal; Open-Meteo
  ein Aufruf je Stadt; keine JAO-Massendaten).
- *D8:* ein Preisaufruf je Validierungswoche.

**Umfang Wind (Strang W) in dieser Reihenfolge, bis das Zeitfenster endet:** S0 → S1a → S1b (nur
Variante (ii), ein Faktor) → S1c → S1d → S1e → S2 → S5 → S8.4 (Jahresgang) → S8.1 (Schwankung) → S6 onshore
mit S1a–S1c → Rest (S3, S4, S8.2, S8.3). **Ausgelassen:** S1b (i) (braucht den Global Wind Atlas), S1f
(nur falls D1 eine Meeresoberflächentemperatur findet und Zeit bleibt), S7 (braucht Prognosen je
Regelzone). Unabhängige Optionen laufen als parallele Options-Subagenten; höchstens einer liest dabei
die Wetterdaten neu, alle anderen arbeiten mit dem D1-Auszug.

## Vorbedingung (prüfen, nicht fragen)

`git status` zeigt keine fremden, nicht committeten Änderungen in `workshop/calibration.py`, `config/`,
`rules/`, `scripts/`, `workshop/wind_*` und den Diagnoseskripten. Sonst: nur A′ (Daten) ausführen,
alles andere auslassen und im Bericht vermerken. Existiert `config/config.m2-wind.yaml` (Option B lief
doch), gilt Entscheidung (b) aus M2c: dann mit dieser Datei als Ausgangspunkt.

## Phase A – M2-Reparatur nach M2c

Ablauf, Optionen S0–S7, Regeln, Subagenten D1/D2 und Ausgaben **wie in `M2c_wind_timeseries.md`**, mit
diesen Ergänzungen. **Umfang, Reihenfolge und eingeschränkte Daten gelten nach 0f** (Strang W; die
Übernahme ins Modell erst am Ende von Strang M):
- Der Methoden-Subagent legt vor S0 das Methodenblatt für S0–S8 fest (Formeln, Bereiche, Merkmale).
- **S8 – Zeitreihen-Merkmale** (nach S5, vor S6; je Merkmal eine Option, Reihenfolge fest; jedes nur mit
  physikalischer Form und höchstens 1–2 Parametern; das Gesamtbudget aus M2c gilt weiter):
  1. *Schwankung:* gleitende Standardabweichung der Windgeschwindigkeit über 3 h am Knoten (Böigkeit,
     räumliche Streuung eines Parks) → Abschlag bei hoher Schwankung (1 Parameter, ≥ 0).
  2. *Rampe:* Änderung der Windgeschwindigkeit zur Vorstunde (Fronten; Anlagen und Prognose reagieren
     verzögert) → Glättung der Leistung über eine kurze Zeitkonstante (1 Parameter, 0–3 h).
  3. *Tagesgang der Stabilität:* Stunde des Tages × Jahreszeit als zwei Harmonische auf den
     Scherungsexponenten (nachts stabiler, mehr Scherung), nur onshore (2 Parameter, Vorzeichen
     physikalisch festgelegt).
  4. *Jahresgang statt Stufen:* je eine Sinus- und Kosinus-Harmonische des Tages im Jahr statt der
     Winter-/Sommer-Kurven aus S0 (2 Parameter); ersetzt S0 nur nach der Regel.
  Richtungssektoren sind S4, Luftdichte ist S5 (nicht doppelt). Zentrierte Fenster sind erlaubt, weil
  das Wetter der ganzen Woche vor dem Lösen bekannt ist; Fenster legt das Methodenblatt fest.
- Nach Phase A: in `M2c_wind_timeseries.md` Status `done` mit Verweis auf den Ordner; in den M2-Notizen
  Option B als „ersetzt durch M2c“ markieren; Option C (Januar nach M4/M5 erneut bewerten) bleibt offen.

## Phase A′ – Daten für M4, M5, M3 und Validierung (parallel zu A)

Daten-Subagenten, Zielordner je Teil, Parameter-Schema `group, item, quantity, value, low, high, unit,
season, source, retrieved, status`. Der Orchestrator prüft und committet je Ordner (0e).

- **D3 Brennstoff und CO2** (`…_plant-costs/fuel_prices_2025.csv`, Monate Dez. 2024–Dez. 2025): Erdgas
  World Bank „Natural gas, Europe“ USD/MMBtu → EUR/MWh_th (EZB-Monatskurs; 1 MMBtu = 0,29307 MWh);
  Steinkohle World Bank „Coal, South African“ (Ersatz „Australian“) USD/t → EUR/MWh_th (Heizwert
  25,1 GJ/t); Öl „Crude oil, Brent“; CO2 EUA-Monatsmittel aus öffentlicher Quelle (Ersatz 74 EUR/t,
  Baseline); Braunkohle variable Brennstoffkosten aus Literatur (Ersatz 7,94 EUR/MWh_th).
- **D4 Wärme** (`…_heat-demand/`, Ergebnis `workshop/heat_index_2025.csv`, 8760 h): Open-Meteo
  Historical API, `temperature_2m`, 2025, zwölf Großstädte mit festen Gewichten (Mio. Einwohner: Berlin
  3.7, Hamburg 1.9, München 1.5, Köln 1.1, Frankfurt 0.77, Stuttgart 0.63, Düsseldorf 0.63, Leipzig
  0.62, Dortmund 0.59, Essen 0.58, Hannover 0.55, Nürnberg 0.53); Tagesmittel geglättet
  1/0.5/0.25/0.125; `max(0, 15 − T)`; Tagesform `data/heat_load_profile_BDEW.csv`; Warmwasser 15 % des
  Winter-Spitzenwerts; normiert 0..1.
- **D5 Kraftwerksparameter** (`…_heat-demand/plant_parameters.csv`): KWK-Anteil je Träger (BNetzA
  Kraftwerksliste → AGEB/Destatis → Ersatz `Set == 'CHP'` aus `powerplants.csv` als `derived`, mit
  Vermerk „überschätzt“); Mindestlast je Träger (Literatur; Ersatz `data/unit_commitment.csv`);
  saisonale Verfügbarkeit; Biomasse-Volllaststunden 2024.
- **D6 Handelskapazitäten** (`…_ntc/ntc_seasonal.csv`, `ntc_vs_model.csv`): Grenzen AT, BE, CH, CZ, DK,
  FR, LU, NL, PL, beide Richtungen, Winter (Okt.–März) und Sommer (Apr.–Sep., Daten nur Apr.–Aug.);
  Quellen in dieser Reihenfolge: ENTSO-E Transparency ohne Schlüssel, ÜNB-Veröffentlichungen, JAO
  (Median der Monate), ENTSO-E/ACER-Berichte; `s_max_pu = 0.7 · min(1, NTC_min / Modell)` je Grenze und
  Saison (Modell GW: CH 14.0, NL 9.5, AT 7.0, DK 5.6, PL 4.9, CZ 4.8, FR 4.4, LU 2.8, BE 1.0).
- **D7 Vermarktung der Erneuerbaren** (`…_res-marketing/res_marketing.csv`): Anteil feste Vergütung vs.
  Direktvermarktung je Technologie; Marktprämien 2025 (Marktwerte ohne September) als Spanne;
  Solarspitzengesetz; Redispatch 2.0 Mindestfaktor (EE 10) und typische Kosten konventionellen
  Redispatchs → `C_REDISP`.
- **D8 Validierungspreise** (`…_validation/`): Day-Ahead-Preise DE-LU der vier Validierungswochen
  (0d), stündlich UTC, mit Sperre gegen September.

## Phase A″ – M1-Reparatur, falls nötig

Nach jedem Modellschritt muss die Diagnose (`diagnostics.py <ordner>`, `report.py <ordner>`, **nie**
ohne Zielordner) ihre Prüfungen bestehen: Preis = `predictions.csv`; Summe der Abregelung je
Technologie ≈ `metrics.csv`; deutsche Energiebilanz geht in beiden Läufen auf (< 1 MW). Schlägt eine
fehl, weil das **Werkzeug** die neue Struktur nicht kennt, wird das Werkzeug repariert. Erwartbar:
neue Verfügbarkeitsdatei (A), aufgeteilte Generatoren (B3, B8; nach `carrier` gruppieren), die Senke aus
B8 (eigener Träger, in Mix und Bilanz, nicht in der Abregelung), leere oder negative Preisbänder.
`scripts/backcast/compute_metrics.py` wird **nie** geändert; der M1-Baseline-Ordner bleibt unverändert.
Jede Reparatur: eigener Commit „M1 repair: …“, Review, Vermerk in der M1-NOTES.md.

## Phase B – Modellschritte (Reihenfolge fest)

Konstanten oben in `workshop/calibration.py` mit Quelle; jede Änderung eine eigene Funktion; bestehende
Funktionen (M2, M2c) bleiben. Alle Dateien, die `calibrate()` liest, in `backcast: calibration_data`.
„Alternativen“ werden nach 0d in der angegebenen Reihenfolge entschieden.

| Schritt | Änderung | Alternativen (Reihenfolge) / Ersatzregel |
|---|---|---|
| **B1 M3b** | Netzlauf: deutsche Solar-Generatoren `marginal_cost = −1000` (letztes Mittel); Marktlauf unverändert | Ersatz bei numerischen Problemen: −200 |
| **B2 M4.1 Preise** | `marginal_cost` aller thermischen Generatoren (alle Länder) = `fuel/eff + VOM + CO2 · Intensität/eff`; VOM und Intensität aus `costs_2025_processed.csv`, Effizienz je Generator; **Preise des Vormonats** der Woche (Testwoche → August) | fehlender Preis: Kostendatenbank |
| **B3 M4.1 Kostenstufen** | deutsche Braunkohle, Steinkohle, GuD je Knoten aufteilen; Summe `p_nom` bleibt, eigene Effizienz und Kosten wie B2 | Alternativen: (1) drei Wirkungsgrad-Klassen je Knoten (Terzile der Anlagen ≥ 50 MW), (2) eine Teilanlage je Anlage ≥ 50 MW plus Sammelanlage. Ohne Anlagendaten: unverändert |
| **B4 M5 Grenzen** | `s_max_pu` aller Leitungen einer deutschen Grenze aus `ntc_vs_model.csv` für die Saison der Woche; DC nach BE `p_max_pu`/`p_min_pu` entsprechend; innere Leitungen 0,7 | Grenze ohne Wert: 0,7 |
| **B5 M4 Verfügbarkeit** | deutsche Thermik `p_max_pu` × saisonale Verfügbarkeit; Biomasse `p_max_pu` = Volllaststunden/8760 | fehlender Wert: unverändert |
| **B6 M4 KWK-Mindestbetrieb** | `p_min_pu(t) = KWK-Anteil × Mindestlast × Wärmefaktor(t)`, je Träger, höchstens `p_max_pu`, beide Läufe | Alternativen für den Wärmefaktor: (1) `heat_index(t)`, (2) konstanter Winter-/Sommerwert (Mittel des Index je Saison). Fehlender KWK-Anteil: Träger auslassen |
| **B7 M4 Braunkohle-Boden** | `p_min_pu = max(p_min_pu, Mindestlast_Braunkohle × p_max_pu)`; als Übergang bis M6 markiert | — |
| **B8 M3a** | deutsche Wind- und Solar-Generatoren in festen Vergütungsanteil (`p_min_pu = p_max_pu`) und Direktvermarktung (`marginal_cost = −Marktprämie`, Mitte der Spanne) aufteilen; je deutschem Knoten eine Senke (`p_max_pu = 0`, `p_min_pu = −1`, `p_nom` = Wind+Solar am Knoten, `marginal_cost = −500`: jede aufgenommene MWh kostet 500 EUR, wirkt also erst bei −500 EUR/MWh); B1 bleibt | fehlende Anteile oder Prämien: auslassen |
| **B9 M3 3b Wind** | Netzlauf: deutsche Wind-Generatoren `marginal_cost = −C_REDISP` | fehlt `C_REDISP`: auslassen |

Nach jedem Schritt zusätzlich berichten (nicht entscheiden): Lastabwurf, Energiebilanz, negative
Preisstunden (Training und Validierung), Nutzung der Senke (B8), Erzeugung je Preisband.

## Abschluss

1. Ablauf nach dem Zeitplan in 0f: Vorbedingung → Stränge D, W, M parallel → Wind-Übernahme →
   Abschluss; A″ nach Bedarf; Commits und Pushes laufend nach 0e. Im Bericht: für jeden Schritt
   „erledigt / zurückgenommen / ausgelassen / ausgelassen (Zeit)“ mit Grund.
2. Punktetabelle in `workshop/plan/README.md`: eine Zeile je ausgeführtem Schritt, mit Spalte für den
   mittleren Preisfehler der Validierungswochen; Statusspalten aktualisiert.
3. Gesamtbericht des Dokumentations-Subagenten in `workshop/interchange/<datum>_autonomous-run/`:
   `NOTES.md` (Tabelle aller Schritte und Optionen: angenommen / verworfen / ausgelassen, Regel und
   Zahlen; Scores Training und Validierung nach jedem Schritt; was für M6 und M7 offen bleibt) und
   `BERICHT.md` auf Deutsch mit der Storyline des M1-Berichts (Ausgangslage → was geändert wurde und
   warum → Wirkung → offene Punkte), Grafiken aus den Diagnoseordnern; `assumptions.csv` vollständig.
4. Letzter Commit und Push; Schlussbericht im Chat mit denselben Punkten, keine Frage.

## Fertig, wenn
- Alles Erledigte ist gepusht; Ausgelassenes ist mit Grund dokumentiert; tatsächliche Dauer gegen das
  Ziel von etwa 90 Minuten berichtet.
- A: jede bearbeitete Option hat eine Bewertung und eine Entscheidung nach der Regel; ausgelassene und
  nicht erreichte Optionen sind benannt; Parameter in ihren Bereichen; Budget eingehalten.
- A′: Datenordner mit Quelle oder `not_found` je Zeile; Wärmeindex 8760 h und Validierungspreise, sofern
  im Zeitfenster erreicht.
- B: jeder Schritt ausgeführt, zurückgenommen oder begründet ausgelassen; jede Änderung mit Score-Zeile,
  Validierungswerten, Diagnose, Review und Commit.
- Jede fertige Einheit gepusht (0e); Methodenblätter vor den Ergebnissen gepusht; Annahmen-Register
  vollständig; M1-Baseline unverändert.

## Startprompt

Für einen neuen Chat in diesem Arbeitsbereich (kein anderer Chat aktiv):

```
Führe den Makro-Schritt AUTO aus. Lies zuerst AGENTS.md, workshop/BACKCAST.md,
workshop/plan/README.md, workshop/plan/M2c_wind_timeseries.md und
workshop/plan/D_auftrag_autonom.md vollständig. Du bist der Orchestrator: Du hältst Plan, Regeln,
Git und workshop/calibration.py; nur du committest und pushst.

Arbeite autonom und ohne Rückfragen nach D_auftrag_autonom.md:
- Prüfe die Vorbedingung, lege workshop/interchange/<heutiges Datum>_autonomous-run/ mit
  assumptions.csv an und notiere die Startzeit.
- Starte die Stränge parallel mit den Subagenten aus .claude/agents (Agent-Tool, subagent_type
  daten-recherche, methode, option-bewertung, entscheidung, dokumentation, review), im Hintergrund wo
  möglich: Strang D (Daten D1–D8, eingeschränkt nach 0f), Strang W (Wind nach M2c, zuerst Methodenblatt,
  dann Optionen in fester Reihenfolge, nur offline), Strang M (Modellschritte B1–B9, B1 sofort).
- Entscheide jede Option nur nach der vorab festgelegten Regel (0d); Trainingsscores und Abregelung
  entscheiden nie. Nichts aus der Testwoche 15.–21. September 2025.
- Nach jedem Modellschritt: Lauf, Diagnose in eigenen Ordner, Review-Subagent, Dokumentation,
  Score-Zeile, Commit; Push nach dem Review (0e, 0f). Methodenblätter vor den Ergebnissen pushen.
- Ziel etwa 90 Minuten (weich, 0f): begonnene Einheiten abschließen, dann in fester Reihenfolge weiter,
  Abschluss immer.
- Am Ende: Gesamt-NOTES, BERICHT.md (Deutsch), vollständiges Annahmen-Register, Status in README, Push,
  und ein Schlussbericht hier im Chat (je Schritt erledigt / zurückgenommen / ausgelassen mit Grund,
  Scores Training und Validierung, tatsächliche Dauer je Strang, offene Punkte für M5b, M6, M7).
```
