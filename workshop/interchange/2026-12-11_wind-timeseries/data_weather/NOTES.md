# D1 Wetter-Auszug (Knoten-Mittel, 2025 ohne September)

**Frage:** stündliche, zellgewichtete Knoten-Mittel von `wnd100m`, `wnd_shear_exp`, `wnd_azimuth`,
`temperature` je deutschem Onshore- und Offshore-Knoten als Eingabe für M2c (S1a, S5, S6; S1f nur bei SST).

**Was getan:** `extract_node_weather.py` liest `/data/europe/raw/data/cutout/archive/v1.0/europe-2025-sarah3-era5.nc`
(atlite cutout, 0.3°) mit xarray, nur die 4 Variablen, Ausschnitt 3.0–15.5 °O / 47–55.8 °N, in vier
Blöcken entlang der Datei-Chunks (2190 h). Die September-Zeitschritte werden nie selektiert (Assert).
Gewichte je Bus = Verfügbarkeit (`resources/de-backcast-2025/availability_matrix_{onwind,offwind-ac,offwind-dc}.nc`)
× Zellfläche (Kugel, km²), normiert je Bus; nur Busse mit Namen `DE…` und Gewicht > 0.
Aufruf: `pixi run python -I extract_node_weather.py <cutout> resources/de-backcast-2025 <dieser Ordner>`.
Laufzeit 19 s, Spitzenspeicher klein (< 1 GB, Ausschnitt ~ 50 MB je Variable und Block).

**Ergebnis:** 8040 Stunden (2025-01-01 00:00 bis 2025-12-31 23:00 UTC, Lücke 1.–30. Sep), 100 Onshore-
und 16 Offshore-Spalten (13 offwind-ac, 3 offwind-dc), keine NaN. Flächengewichtetes Mittel wnd100m
(ohne Sep): onshore 5.3 m/s (Busse 2.7–6.7; Norden ~6.6, Alpenvorland 2.7–3.7), offshore 9.16 m/s
(Busse 5.7–9.5; Nordsee-DC-Fläche DE0 36AC 9.46, Ostsee-DC 8.7, küstennahe AC-Flächen 7.2–8.4).

## Dateien
- `onwind_<var>.csv.gz`, `offwind_<var>.csv.gz`, `<var>` ∈ `wnd100m` (m/s), `wnd_shear_exp` (1),
  `wnd_azimuth` (rad, 0..2π), `temperature` (°C, 2 m), `u100`, `v100` (m/s, gewichtete Komponenten).
  Index `time_utc` (naiv UTC, stündlich), Spalten `<carrier>|<bus>`, z. B. `onwind|DE0 10AC`,
  `offwind-ac|DE0 36AC`, `offwind-dc|DE0 36AC` (ac und dc desselben Busses getrennt, da andere Flächen).
- `buses.csv`: `bus, tech, carrier, x, y` (gewichteter Schwerpunkt, °), `weight_sum_km2`
  (Σ Verfügbarkeit × Fläche = verfügbare Fläche km²; zum Zusammenfassen von ac/dc), `n_cells`.
- `extract_node_weather.py`, `.gitignore` (`raw/`, leer).

## Ausrichtung Zeit
- ERA5-Wind (u100/v100 → wnd100m, Azimut, Scherung) und 2-m-Temperatur sind **Momentanwerte**
  (GRIB `stepType = instant`, `dataType = an`) zum Zeitstempel. Nur die Strahlung ist Mittel der
  Vorstunde (atlite `era5.py`, Zeitversatz −30 min nur für die Sonnenposition).
- Modell-Snapshots sind naive UTC-Stundenanfänge (`scripts/backcast/common.py`; Woche 2025-01-06:
  `2025-01-03 23:00` … `2025-01-12 22:00`, 216 h). pypsa-eur übernimmt die Cutout-Zeit unverschoben,
  also: Zeile `t` hier = Snapshot `t` im Modell = Momentanwert am **Anfang** der Modellstunde
  (nicht Stundenmitte). Kein Versatz anwenden, um konsistent mit den Modellprofilen zu bleiben.

## Prüfungen
- NaN: 0. Stunden: 8040 = 8760 − 720 (Sep). Monate 1–8, 10–12. Index monoton.
- wnd100m Bereich: onshore 0.12–21.2, offshore 0.14–27.0 m/s.
- Plausibilität: offshore Nordsee 9.5 m/s im erwarteten Bereich (~9–10); onshore 5.3 m/s **unter** der
  Erwartung 6–7 m/s des Auftrags, getrieben vom Süden (ERA5 ist über komplexem Gelände bekanntlich
  langsam; zudem fehlt September, und 2025 wurde im Auftrag nicht als Normaljahr geprüft). Keine
  Korrektur angewendet, das ist Sache von S1b.
- Scherexponent median: onshore 0.24, offshore 0.14 (Nordsee fern 0.08) – plausibel.
- Temperaturmittel ~9.8 °C onshore, ~10.0 °C offshore (ohne Sep).

## Meeresoberflächentemperatur (für S1f)
**Nein.** Der Cutout enthält `temperature` (= ERA5 `2t`, 2-m-Lufttemperatur), `dewpoint temperature`
und `soil temperature` (= ERA5 `stl4`, Bodentemperatur Schicht 4, 100–289 cm, `depthBelowLandLayer`) –
kein `sst`, keine Hauttemperatur. `stl4` ist kein SST-Ersatz. S1f bleibt ausgelassen (Daten fehlen).

## Annahmen
1. West-Grenze des Ausschnitts 3.0 °O statt 5.5 °O: die offwind-dc-Gewichte deutscher Busse reichen bis
   3.3 °O (AWZ „Entenschnabel“); mit 5.5 °O gingen Gewichte verloren (Assert schlug fehl).
2. Zellgewicht = Verfügbarkeit × sphärische Zellfläche (wie pypsa-eur `build_renewable_profiles`, dort
   Fläche in EPSG:3035; Unterschied < 1 % je Zelle).
3. Azimut als Vektormittel `atan2(Σw·u, Σw·v)` mit `u = ws·sin(az)`, `v = ws·cos(az)` (geschwindigkeits-
   gewichtet). Konvention wie atlite: `az = arctan2(u100, v100)`, also Richtung, **in die** der Wind weht.
4. Busse ohne Verfügbarkeit (Gewicht 0) weggelassen: offwind-ac 1 von 14, offwind-dc 11 von 14 DE-Bussen.
5. Lesen in Datei-Chunk-Blöcken: HDF5 dekomprimiert den Chunk Jul–Sep intern ganz, September-Werte
   werden aber nie selektiert oder gespeichert (Wetter wäre ohnehin erlaubt).

## Lücken
- Keine Zellreihen und kein ERA5-Jahresmittel je Zelle (S1b (i)/S3; nach 0f eingeschränkt).
- September fehlt absichtlich; für Testwochen-Läufe kommt das Wetter aus dem Modell selbst.
- Variable-Metadaten von `wnd_azimuth` im Cutout tragen fälschlich die GRIB-Attribute von `u100`
  (nur Metadaten; Werte 0..2π geprüft).

## Ergänzung: ganzes Jahr für die Modellübernahme (Orchestrator-Entscheidung, Register)
- Schalter `--full-year` im selben Skript: alle 8760 h 2025 einschließlich September (nur **Wetter**,
  das ist erlaubt und bereits im Modell; keine beobachteten Ergebnisse). Ausgabe
  `full_<tech>_<var>.csv.gz`, gleiche Spalten und Einheiten; `buses.csv` wird dabei nicht neu geschrieben.
  Aufruf: `pixi run python -I extract_node_weather.py <cutout> resources/de-backcast-2025 <ordner> --full-year` (20 s).
- **Nur für die Übernahme ins Modell (alle Wochen inkl. Testwoche). Fits und CV nutzen ausschließlich
  die Dateien ohne September** (`<tech>_<var>.csv.gz`), die unverändert sind (md5 vor/nach geprüft).
- Prüfungen: 12 Dateien mit je 8760 h (davon 720 im September), 0 NaN, Spalten identisch, und alle
  Werte außerhalb Septembers zeichengleich mit den Dateien ohne September.
