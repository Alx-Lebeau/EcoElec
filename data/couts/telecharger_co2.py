# /// script
# dependencies = ["pandas>=2.2", "certifi"]
# ///
"""Télécharge le prix trimestriel du quota européen de CO₂ (EUA), en €/t.

Source : Banque centrale européenne, hypothèses techniques des projections
macroéconomiques des services de l'Eurosystème (jeu de données MPD), série
« Carbon price - EU allowance per metric ton ». Chaque exercice de projection
publie une version de la série (`VINTAGE` : S = été/septembre, W = hiver/mars,
suivi de l'année) : reprendre la plus récente sur https://data.ecb.europa.eu.

Sortie : une ligne par trimestre observé (les trimestres projetés, statut « F »,
sont écartés), prix en €/t.

    uv run data/couts/telecharger_co2.py
"""

import ssl
from pathlib import Path
from urllib.request import Request, urlopen

import certifi
import pandas as pd

VINTAGE = "S26"  # projections de septembre 2026
ECB = f"https://data-api.ecb.europa.eu/service/data/MPD/Q.U2.ETS.E.{VINTAGE}.0000?format=csvdata"
OUTPUT = Path(__file__).with_name("prix-co2-trimestriel.csv")
# Certificats de certifi : la chaîne du serveur de la BCE manque au magasin par défaut.
SSL = ssl.create_default_context(cafile=certifi.where())


def main() -> None:
    request = Request(ECB, headers={"User-Agent": "EcoElec-telecharger/1.0"})
    with urlopen(request, context=SSL) as response:
        raw = pd.read_csv(response)
    observed = raw[(raw["OBS_STATUS"] == "A") & raw["OBS_VALUE"].notna()]
    data = pd.DataFrame(
        {"trimestre": observed["TIME_PERIOD"], "co2_eur_t": observed["OBS_VALUE"].round(1)}
    )
    data.to_csv(OUTPUT, index=False)
    print(f"{OUTPUT.name} : {data['trimestre'].iloc[0]} à {data['trimestre'].iloc[-1]}")


if __name__ == "__main__":
    main()
