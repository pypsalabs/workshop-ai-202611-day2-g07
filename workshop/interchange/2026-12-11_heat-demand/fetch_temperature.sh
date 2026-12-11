#!/bin/bash
# Download hourly 2 m temperature 2025 (UTC) per city from Open-Meteo Historical API.
# Weather only (allowed for the whole year incl. test week); no market data.
set -e
OUT="$(dirname "$0")/raw/openmeteo"; mkdir -p "$OUT"
while IFS=, read -r name lat lon; do
  curl -s --fail -o "$OUT/$name.json" "https://archive-api.open-meteo.com/v1/archive?latitude=$lat&longitude=$lon&start_date=2025-01-01&end_date=2025-12-31&hourly=temperature_2m&timezone=UTC"
  sleep 1
done <<CITIES
berlin,52.52,13.405
hamburg,53.55,9.993
muenchen,48.137,11.575
koeln,50.938,6.96
frankfurt,50.11,8.682
stuttgart,48.776,9.183
duesseldorf,51.227,6.774
leipzig,51.34,12.375
dortmund,51.514,7.468
essen,51.456,7.012
hannover,52.375,9.732
nuernberg,49.452,11.077
CITIES
