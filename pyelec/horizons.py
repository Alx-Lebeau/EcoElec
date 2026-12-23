"""Horizons d'échange de l'électricité : pourquoi le marché spot se tient la veille.

Deux contraintes opposées selon le délai avant la livraison : les prévisions
s'améliorent quand la livraison approche, le temps pour mobiliser les centrales
diminue. Le J-1 laisse le temps de démarrer presque toutes les centrales, avec des
prévisions déjà fiables.

Données :

- `data/previsions/erreur-previsions-2025.csv` : erreur moyenne des prévisions de
  température et de vent selon l'échéance (Open-Meteo, modèle IFS du CEPMMT) ;
- `data/exploitation/demarrage-centrales.csv` : délais de démarrage à chaud, tiède
  et froid par filière (AIE, 2018).

Fonctions :

- `load_forecast_errors`, `relative_errors`, `forecast_errors` : erreur selon
  l'échéance, en indice base 100 au J-1 ;
- `load_start_up_times`, `start_up_times` : délais de démarrage, fenêtre du J-1 ;
- `market_timeline` : frise des marchés, des marchés à terme à l'ajustement.

Usage :

    from pyelec import horizons, style
    style.use()
    fig, ax = plt.subplots()
    horizons.start_up_times(ax, horizons.load_start_up_times())
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from pyelec.dispatch import DEMAND
from pyelec.palette import color, label
from pyelec.paths import DATA_DIR
from pyelec.schema import TEXT, TEXT_LIGHT, _shade
from pyelec.svg import step

# Délai entre l'enchère du marché spot (la veille à midi) et la livraison, de la
# première à la dernière heure du lendemain (heures).
SPOT_LEAD_HOURS = (12, 36)

# Filières montrées, de la plus lente à la plus rapide.
PLANTS = ["nucleaire", "ccg", "tac", "hydraulique"]

# Graduations de l'axe des délais (minutes, libellé).
DURATION_TICKS = [(1, "1 min"), (10, "10 min"), (60, "1 h"), (600, "10 h"), (2880, "2 jours")]

TEMPERATURE = "#d9822b"
WIND = color("eolien")

# Colonne de `load_forecast_errors` → (nom, unité, couleur).
FORECAST_SERIES = {
    "temperature_c": ("température", "°C", TEMPERATURE),
    "vent_100m_m_s": ("vent à 100 m", "m/s", WIND),
}


def load_forecast_errors(year: int = 2025) -> pd.DataFrame:
    """Erreur absolue moyenne par échéance (jours) : `temperature_c`, `vent_100m_m_s`."""
    path = DATA_DIR / "previsions" / f"erreur-previsions-{year}.csv"
    return pd.read_csv(path).set_index("echeance_jours")


def relative_errors(errors: pd.DataFrame) -> pd.DataFrame:
    """Erreurs en indice, base 100 à l'échéance d'un jour (J-1) : variables d'unités
    différentes sur un même axe."""
    return errors / errors.loc[1] * 100


def load_start_up_times() -> pd.DataFrame:
    """Délais de démarrage par filière : du plus rapide (à chaud) au plus lent (à froid).

    Colonnes : `min_minutes`, `max_minutes`, `etats` (états renseignés), indexées par
    filière dans l'ordre de `PLANTS`.
    """
    raw = pd.read_csv(DATA_DIR / "exploitation" / "demarrage-centrales.csv")
    times = raw.groupby("filiere").agg(
        min_minutes=("min_minutes", "min"),
        max_minutes=("max_minutes", "max"),
        etats=("etat", lambda s: ", ".join(s)),
    )
    return times.loc[PLANTS]


def forecast_errors(ax: plt.Axes, errors: pd.DataFrame) -> None:
    """Erreur moyenne des prévisions selon l'échéance, base 100 au J-1, du J-7 au J-1
    (le temps s'écoule vers la droite)."""
    days = errors.index.to_numpy()
    index = relative_errors(errors)
    ax.axvspan(1.6, 0.4, color=_shade(DEMAND, 0.86), lw=0)
    far = days.max()
    for col, (name, _, c) in FORECAST_SERIES.items():
        ax.plot(days, index[col], color=c, lw=2.5, marker="o", ms=5)
        above = index.loc[far, col] == index.loc[far].max()
        ax.annotate(name, (far, index.loc[far, col]), xytext=(0, 12 if above else -12),
                    textcoords="offset points", ha="center", va="bottom" if above else "top",
                    color=c, fontsize=12, fontweight="bold")  # fmt: skip
    ax.set_xlim(far + 0.6, 0.4)
    ax.set_xticks(days, [f"J-{d}" for d in days])
    top = index.max().max() * 1.18
    ax.set_ylim(0, top)
    ax.set_ylabel("Erreur, base 100 au J-1", color=TEXT, fontsize=12)
    ax.text(1, top * 0.97, "spot", ha="center", va="top", color=DEMAND, fontsize=12,
            fontweight="bold")  # fmt: skip
    _style(ax)


def start_up_times(ax: plt.Axes, times: pd.DataFrame) -> None:
    """Délai de démarrage par filière (échelle logarithmique), du plus rapide au plus
    lent, et délai laissé par le marché spot entre l'enchère et la livraison."""
    lo, hi = (h * 60 for h in SPOT_LEAD_HOURS)
    ax.axvspan(lo, hi, color=_shade(DEMAND, 0.86), lw=0)
    ax.text(np.sqrt(lo * hi), -0.75, "spot", ha="center", va="center", color=DEMAND,
            fontsize=12, fontweight="bold")  # fmt: skip
    for y, (plant, row) in enumerate(times.iterrows()):
        c = color(plant)
        if row.max_minutes > row.min_minutes:
            ax.barh(y, row.max_minutes - row.min_minutes, left=row.min_minutes, height=0.5,
                    color=_shade(c, 0.3), ec=c, lw=1.5)  # fmt: skip
        else:
            ax.plot(row.min_minutes, y, "o", color=c, ms=9)
        if "froid" in row.etats:
            ax.text(row.min_minutes / 1.15, y, "à chaud", ha="right", va="center",
                    color=TEXT_LIGHT, fontsize=10.5)  # fmt: skip
            ax.text(row.max_minutes * 1.15, y, "à froid", ha="left", va="center",
                    color=TEXT_LIGHT, fontsize=10.5)  # fmt: skip
    ax.set_xscale("log")
    ax.set_xlim(0.5, 2880 * 4)
    ax.set_xticks([m for m, _ in DURATION_TICKS], [t for _, t in DURATION_TICKS])
    ax.minorticks_off()
    ax.set_yticks(range(len(times)), [label(p) for p in times.index], fontsize=12)
    ax.set_ylim(len(times) - 0.4, -1.1)
    ax.set_xlabel("Délai de démarrage", color=TEXT, fontsize=12)
    _style(ax)
    ax.tick_params(axis="y", length=0, colors=TEXT)


def _style(ax: plt.Axes) -> None:
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", alpha=0.3)
    ax.tick_params(colors=TEXT_LIGHT, labelsize=11)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(TEXT_LIGHT)


# Frise : (nom, moment, rôle), de la plus lointaine à la plus proche de la livraison.
MARKETS = [
    ("Marchés à terme", "des années à la veille", "se couvrir contre\nle risque de prix"),
    ("Spot J-1", "la veille à midi", "programmer\nles centrales"),
    ("Infrajournalier", "de la veille au jour même", "corriger\nles prévisions"),
    ("Ajustement", "en temps réel, par RTE", "équilibrer\nà chaque instant"),
]


def market_timeline(ax: plt.Axes, highlight: str = "Spot J-1") -> None:
    """Frise des marchés, du plus lointain à la livraison (sans échelle de temps)."""
    n, w, gap = len(MARKETS), 2.3, 0.25
    ax.set_xlim(-0.05, n * (w + gap) + 1.1)
    ax.set_ylim(-0.55, 1.05)
    ax.axis("off")
    for i, (name, when, role) in enumerate(MARKETS):
        with step(ax, i + 1):
            x = i * (w + gap)
            c = DEMAND if name == highlight else TEXT_LIGHT
            ax.add_patch(FancyBboxPatch((x, 0.05), w, 0.95, fc=_shade(c, 0.86), ec=c, lw=2,
                                        boxstyle="round,pad=0,rounding_size=0.08"))  # fmt: skip
            ax.text(x + w / 2, 0.8, name, ha="center", va="center", color=_shade(c, -0.35),
                    fontsize=13, fontweight="bold")  # fmt: skip
            ax.text(x + w / 2, 0.38, role, ha="center", va="center", color=TEXT, fontsize=11.5,
                    linespacing=1.15)  # fmt: skip
            ax.text(x + w / 2, -0.33, when, ha="center", va="center", color=TEXT_LIGHT,
                    fontsize=11.5)  # fmt: skip
    end = n * (w + gap) - gap + 0.15
    ax.add_patch(FancyArrowPatch((0, -0.1), (end, -0.1), arrowstyle="-|>", mutation_scale=16,
                                 color=TEXT, lw=1.5))  # fmt: skip
    ax.text(end + 0.08, -0.1, "livraison", ha="left", va="center", color=TEXT, fontsize=11.5,
            fontweight="bold")  # fmt: skip
