"""Équilibrage : réponse à la météo, erreurs de prévision et arrêts fortuits.

Données :

- `data/production/reponse-meteo-2025.csv` : production éolienne et solaire horaire,
  avec le vent et le rayonnement moyens sur la France ;
- `data/exploitation/erreurs-prevision-2026.csv` : prévision de la veille et réalisé,
  consommation, éolien et solaire ;
- `data/exploitation/panne-golfech-2-*.csv` : arrêt fortuit d'un réacteur, versions
  successives du message d'indisponibilité et production du groupe ;
- `data/exploitation/frequence-*.csv` : fréquence du réseau la nuit de cet arrêt, seconde
  par seconde, et distribution sur le mois ;
- `data/exploitation/besoins-*.csv` : volumes de réserve recherchés par RTE ;
- `data/exploitation/capacites-reglage.csv` : variation de puissance possible par filière.

Fonctions :

- `load_weather_response`, `mean_response` : données et production moyenne par classe ;
- `load_forecast_gaps`, `forecast_gap_summary` : erreurs de prévision et leur ampleur ;
- `load_imbalance` : erreurs de prévision et panne, réunies heure par heure ;
- `load_outage`, `outage_summary` : données et grandeurs utiles de la panne ;
- `load_frequency`, `frequency_drop`, `frequency_summary` : fréquence, chute à l'arrêt du
  groupe, ampleur des écarts ;
- `load_reserve_needs`, `load_mfrr_profile`, `load_capabilities` : besoins de réserve, et
  part de la puissance qu'un moyen peut mobiliser à temps.

Figures : `pyelec.echarts.balancing`.
"""

import numpy as np
import pandas as pd

from pyelec.paths import DATA_DIR

# Filière → (colonne météo, colonne de production, largeur des classes)
RESPONSES = {
    "eolien": ("vent_100m_m_s", "eolien_gw", 1),
    "solaire": ("rayonnement_w_m2", "solaire_gw", 50),
}


def load_weather_response(year: int = 2025) -> pd.DataFrame:
    """Production (GW) et météo, heure par heure (colonnes de `RESPONSES`)."""
    return pd.read_csv(DATA_DIR / "production" / f"reponse-meteo-{year}.csv")


def mean_response(data: pd.DataFrame, plant: str, min_hours: int = 20) -> pd.Series:
    """Production moyenne (GW) par classe de vent ou de rayonnement, indexée par le
    milieu de la classe. Classes de moins de `min_hours` heures écartées."""
    driver, output, width = RESPONSES[plant]
    middle = (np.floor(data[driver] / width) + 0.5) * width
    groups = data.groupby(middle)[output]
    return groups.mean()[groups.size() >= min_hours]


def load_forecast_gaps(year: int = 2026) -> pd.DataFrame:
    """Erreurs de prévision de la veille (GW, prévu moins réalisé), par heure de Paris.

    Colonnes `conso`, `eolien`, `solaire`, leur total `residuelle` (consommation moins éolien
    moins solaire) et `jour`, faux la nuit : prévision solaire sous 1 % de son maximum. La
    nuit, l'erreur solaire est mise à zéro (le réalisé publié garde un plancher nocturne).
    """
    raw = pd.read_csv(
        DATA_DIR / "exploitation" / f"erreurs-prevision-{year}.csv",
        parse_dates=["heure_utc"],
        index_col="heure_utc",
    )
    day = raw["solaire_prevu_gw"] > 0.01 * raw["solaire_prevu_gw"].max()
    gaps = pd.DataFrame(
        {
            "conso": raw["conso_prevue_gw"] - raw["conso_realisee_gw"],
            "eolien": raw["eolien_prevu_gw"] - raw["eolien_realise_gw"],
            "solaire": (raw["solaire_prevu_gw"] - raw["solaire_realise_gw"]).where(day, 0),
        }
    )
    gaps["residuelle"] = gaps["conso"] - gaps["eolien"] - gaps["solaire"]
    gaps["jour"] = day
    gaps.index = gaps.index.tz_localize("UTC").tz_convert("Europe/Paris")
    return gaps


def gap_values(gaps: pd.DataFrame, name: str) -> pd.Series:
    """Contribution d'une grandeur à l'erreur sur la consommation résiduelle (GW) : signe
    inversé pour l'éolien et le solaire. Solaire : heures de jour seulement."""
    values = gaps.loc[gaps["jour"], name] if name == "solaire" else gaps[name]
    return -values if name in ("eolien", "solaire") else values


def forecast_gap_summary(gaps: pd.DataFrame) -> pd.DataFrame:
    """Par grandeur (GW) : `mean_abs`, erreur absolue moyenne, `low` et `high`, bornes
    entre lesquelles tombent 90 % des heures. Signes de `gap_values`."""
    names = ["conso", "eolien", "solaire", "residuelle"]
    values = {name: gap_values(gaps, name) for name in names}
    return pd.DataFrame(
        {
            name: {"mean_abs": v.abs().mean(), "low": v.quantile(0.05), "high": v.quantile(0.95)}
            for name, v in values.items()
        }
    ).T


def load_outage() -> tuple[pd.DataFrame, pd.Series]:
    """Versions du message (dates converties) et production du groupe (MW)."""
    folder = DATA_DIR / "exploitation"
    notices = pd.read_csv(
        folder / "panne-golfech-2-annonces.csv",
        parse_dates=["publication", "debut", "fin_annoncee"],
    ).set_index("version")
    output = pd.read_csv(folder / "panne-golfech-2-production.csv", parse_dates=["heure_locale"])
    return notices, output.set_index("heure_locale")["production_mw"]


def outage_summary(notices: pd.DataFrame, output: pd.Series) -> dict:
    """Grandeurs de la panne : `start`, `end`, `days` (durée finale), `first_days` (durée
    annoncée d'abord), `notice_minutes` (délai entre l'arrêt et la première annonce),
    `lost_mw` (production juste avant l'arrêt), `postponed` (reports du retour)."""
    start, returns = notices["debut"].iloc[0], notices["fin_annoncee"]
    day = pd.Timedelta(days=1)
    return {
        "start": start,
        "end": returns.iloc[-1],
        "days": (returns.iloc[-1] - start) / day,
        "first_days": (returns.iloc[0] - start) / day,
        "notice_minutes": (notices["publication"].iloc[0] - start) / pd.Timedelta(minutes=1),
        # Quart d'heure complet avant l'arrêt
        "lost_mw": float(output[: start - pd.Timedelta(minutes=15)].iloc[-1]),
        "postponed": int((returns.diff() > pd.Timedelta(0)).sum()),
    }


def load_imbalance(
    gaps: pd.DataFrame, notices: pd.DataFrame, output: pd.Series, start: str, days: int
) -> pd.DataFrame:
    """Écart au programme de la veille (GW), heure par heure sur `days` jours dès `start`.

    Colonnes `conso`, `eolien`, `solaire` (signes de `gap_values`), `panne` et `total`. Positif :
    système long. La panne compte tant que le marché spot ne l'a pas prise en compte : jusqu'à
    la fin du dernier jour dont l'enchère, la veille à midi, précède la première annonce.
    """
    hours = pd.date_range(pd.Timestamp(start, tz=gaps.index.tz), periods=24 * days, freq="h")
    part = gaps.reindex(hours)
    result = pd.DataFrame({"conso": part["conso"], "eolien": -part["eolien"],
                           "solaire": -part["solaire"]})  # fmt: skip
    known = notices["publication"].iloc[0]
    auction = known.normalize() + pd.Timedelta(hours=12)
    settled = known.normalize() + pd.Timedelta(days=1 if known < auction else 2)
    before = outage_summary(notices, output)["lost_mw"]
    lost = (output - before).where(output.index >= notices["debut"].iloc[0].floor("15min"), 0)
    lost = lost.where(lost.index < settled, 0) / 1000
    hourly = lost.resample("h").mean()
    hourly.index = hourly.index.tz_localize(gaps.index.tz, ambiguous="NaT", nonexistent="NaT")
    result["panne"] = hourly[hourly.index.notna()].reindex(hours).fillna(0)
    result["total"] = result.sum(axis=1, skipna=False)
    return result


NOMINAL = 50  # fréquence nominale (Hz)


def load_frequency() -> tuple[pd.Series, pd.Series]:
    """Fréquence (Hz) la nuit de l'arrêt, par seconde, et nombre de secondes par classe de
    fréquence sur le mois."""
    folder = DATA_DIR / "exploitation"
    night = pd.read_csv(folder / "frequence-2026-10-14.csv", parse_dates=["heure_locale"])
    month = pd.read_csv(folder / "frequence-distribution-2026-10.csv")
    return (
        night.set_index("heure_locale")["frequence_hz"],
        month.set_index("frequence_hz")["secondes"],
    )


def frequency_drop(night: pd.Series, seconds: int = 10) -> tuple[pd.Timestamp, float]:
    """Plus forte chute en `seconds` secondes : instant du début, ampleur (mHz)."""
    change = night.diff(seconds)
    return change.idxmin() - pd.Timedelta(seconds=seconds), -1000 * float(change.min())


def frequency_summary(month: pd.Series, band: float = 50) -> dict:
    """Part du temps à moins de `band` mHz de la valeur nominale (`share`), écart absolu
    moyen (`mean_abs`) et maximal (`largest`), en mHz."""
    gap = 1000 * np.abs(month.index.to_numpy() - NOMINAL)
    weights = month / month.sum()
    return {
        "share": float(weights[gap < band].sum()),
        "mean_abs": float((weights * gap).sum()),
        "largest": float(gap.max()),
    }


# Minimum exigé de toute unité raccordée en 225 ou 400 kV (% de la puissance maximale)
REQUIRED = {"fcr": 2.5, "afrr": 4.5}
AFRR_MINUTES = 5  # délai d'activation complète de l'aFRR


def load_reserve_needs() -> pd.DataFrame:
    """Besoin de RTE par réserve (`besoin_mw`), délai de mobilisation complète (`delai_min`),
    coût et prix moyens, indexé par réserve."""
    return pd.read_csv(DATA_DIR / "exploitation" / "besoins-reserve.csv", index_col="reserve")


def load_mfrr_profile() -> pd.DataFrame:
    """Besoin cible de mFRR par tranche de 4 heures, hiver 2026-2027 (MW)."""
    return pd.read_csv(DATA_DIR / "exploitation" / "besoins-mfrr-hiver-2026.csv")


def load_capabilities() -> pd.DataFrame:
    """Puissance mobilisable à temps par un moyen en marche (% de sa puissance nominale).

    Colonnes `fcr_min`, `fcr_max` (en 30 secondes), `afrr_min`, `afrr_max` (en
    `AFRR_MINUTES` minutes) : la rampe multipliée par le délai, dans la limite de la plage
    entre puissance minimale et puissance maximale, ou la bande de réglage si elle est connue.
    """
    raw = pd.read_csv(DATA_DIR / "exploitation" / "capacites-reglage.csv", index_col="moyen")
    room = 100 - raw["puissance_min_pct"]
    result = {}
    for end in ("min", "max"):
        result[f"fcr_{end}"] = raw[f"variation_30s_{end}_pct"]
        ramp = (raw[f"rampe_{end}_pct_min"] * AFRR_MINUTES).clip(upper=room)
        result[f"afrr_{end}"] = raw[f"bande_{end}_pct"].fillna(ramp)
    return pd.DataFrame(result)


# Écart de fréquence qui libère toute la réserve primaire (mHz). RTE, documentation technique
# de référence, article 5.1.1, tableau des paramètres du réglage primaire.
FCR_FULL_MHZ = 200
