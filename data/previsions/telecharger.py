"""Erreur moyenne des prévisions météorologiques selon leur échéance (1 à 7 jours).

Source : Open-Meteo, archive des prévisions passées (« Previous Runs API »), modèle
IFS du Centre européen de prévision météorologique à moyen terme (CEPMMT, ECMWF en
anglais) à 0,25°. Licence CC BY 4.0 (Open-Meteo et données ouvertes du CEPMMT).

Pour chaque heure de l'année, la prévision émise N jours plus tôt
(`<variable>_previous_dayN`) est comparée à la prévision du jour même, prise comme
référence. Erreur absolue moyenne sur l'année, puis moyenne des points :

- température à 2 m : grandes agglomérations (lieux de consommation) ;
- vent à 100 m (hauteur des éoliennes) : zones de parcs éoliens.

    uv run python data/previsions/telecharger.py 2025
"""

import csv
import json
import sys
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

HERE = Path(__file__).parent
API = "https://previous-runs-api.open-meteo.com/v1/forecast"
MODEL = "ecmwf_ifs025"
LEADS = range(1, 8)  # échéances (jours)

# (latitude, longitude)
CITIES = {
    "Paris": (48.86, 2.35),
    "Lyon": (45.76, 4.84),
    "Marseille": (43.30, 5.37),
    "Lille": (50.63, 3.06),
    "Toulouse": (43.60, 1.44),
    "Bordeaux": (44.84, -0.58),
    "Nantes": (47.22, -1.55),
    "Strasbourg": (48.57, 7.75),
}
WIND_SITES = {
    "Somme (Abbeville)": (50.10, 1.83),
    "Aisne (Saint-Quentin)": (49.85, 3.29),
    "Marne (Châlons-en-Champagne)": (48.96, 4.36),
    "Aude (Narbonne)": (43.18, 3.00),
    "Côtes-d'Armor (Saint-Brieuc)": (48.51, -2.76),
}


def _mean_errors(points: dict, variable: str, year: int) -> list[float]:
    """Erreur absolue moyenne par échéance, moyenne des points."""
    hourly = [variable] + [f"{variable}_previous_day{d}" for d in LEADS]
    query = urlencode(
        {
            "latitude": ",".join(str(p[0]) for p in points.values()),
            "longitude": ",".join(str(p[1]) for p in points.values()),
            "hourly": ",".join(hourly),
            "models": MODEL,
            "start_date": f"{year}-01-01",
            "end_date": f"{year}-12-31",
            "wind_speed_unit": "ms",
        }
    )
    with urlopen(f"{API}?{query}") as response:
        results = json.load(response)
    errors = []
    for d in LEADS:
        per_point = []
        for r in results:
            ref, fc = r["hourly"][variable], r["hourly"][f"{variable}_previous_day{d}"]
            gaps = [
                abs(f - o) for f, o in zip(fc, ref, strict=True) if f is not None and o is not None
            ]
            per_point.append(sum(gaps) / len(gaps))
        errors.append(sum(per_point) / len(per_point))
    return errors


def main(year: int) -> None:
    temperature = _mean_errors(CITIES, "temperature_2m", year)
    wind = _mean_errors(WIND_SITES, "wind_speed_100m", year)
    with (HERE / f"erreur-previsions-{year}.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["echeance_jours", "temperature_c", "vent_100m_m_s"])
        for d, t, w in zip(LEADS, temperature, wind, strict=True):
            writer.writerow([d, round(t, 2), round(w, 2)])
    print(f"{year} : température {temperature[0]:.2f} → {temperature[-1]:.2f} °C")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2025)
