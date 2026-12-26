"""Production éolienne et solaire horaire de la France, avec le vent et le rayonnement.

Sources :

- production : RTE, « Données éCO2mix nationales consolidées et définitives » (ODRÉ,
  Licence Ouverte v2.0), pas de 30 minutes moyenné par heure (GW) ;
- météo : réanalyse ERA5 (Copernicus), vent à 100 m et rayonnement moyens sur la
  France, lus dans le store du projet EnerCast (`clean/era5.weather`). Le script
  demande donc un accès à ce store, au contraire des scripts `telecharger*.py`.

    uv run --with duckdb python data/production/extraire_reponse_meteo.py 2025
"""

import csv
import io
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import duckdb

API = "https://odre.opendatasoft.com/api/explore/v2.1/catalog/datasets/{}/exports/csv"
STORE = Path("/srv/enercast-data/clean/era5.weather/FR")
HERE = Path(__file__).parent
WEATHER = {"era5.weather.wind100_ms": "vent", "era5.weather.ssrd_wm2": "rayonnement"}


def load_production(year: int) -> dict[datetime, dict[str, float]]:
    """Production moyenne par heure UTC (GW)."""
    query = urlencode(
        {
            "select": "date_heure, eolien, solaire",
            "where": f"date_heure >= '{year}-01-01T00:00:00' "
            f"and date_heure < '{year + 1}-01-01T00:00:00'",
            "delimiter": ";",
            "timezone": "UTC",
        }
    )
    with urlopen(f"{API.format('eco2mix-national-cons-def')}?{query}") as response:
        text = response.read().decode("utf-8-sig")
    values = defaultdict(lambda: defaultdict(list))
    for r in csv.DictReader(io.StringIO(text), delimiter=";"):
        t = datetime.fromisoformat(r["date_heure"]).astimezone(UTC).replace(minute=0)
        for c in ("eolien", "solaire"):
            if r[c]:
                values[t][c].append(float(r[c]) / 1000)
    return {t: {c: sum(x) / len(x) for c, x in v.items()} for t, v in values.items()}


def load_weather(year: int) -> dict[datetime, dict[str, float]]:
    """Vent à 100 m (m/s) et rayonnement (W/m²), dernière version de chaque heure UTC."""
    rows = duckdb.execute(
        """select ts_utc, series_id, arg_max(value, retrieved_at)
           from read_parquet($files) where series_id in (select unnest($series))
           group by all""",
        {"files": f"{STORE}/{year}/**/*.parquet", "series": list(WEATHER)},
    ).fetchall()
    values = defaultdict(dict)
    for t, series, value in rows:
        values[t.replace(tzinfo=UTC)][WEATHER[series]] = value
    return values


def main(year: int) -> None:
    production, weather = load_production(year), load_weather(year)
    hours = [
        t
        for t in sorted(production)
        if {"eolien", "solaire"} <= set(production[t]) and len(weather.get(t, {})) == 2
    ]
    with (HERE / f"reponse-meteo-{year}.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["heure_utc", "vent_100m_m_s", "eolien_gw", "rayonnement_w_m2", "solaire_gw"]
        )
        for t in hours:
            p, w = production[t], weather[t]
            writer.writerow(
                [t.strftime("%Y-%m-%d %H:%M"), round(w["vent"], 2), round(p["eolien"], 2),
                 round(w["rayonnement"]), round(p["solaire"], 2)]
            )  # fmt: skip
    print(f"{year} : {len(hours)} heures")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2025)
