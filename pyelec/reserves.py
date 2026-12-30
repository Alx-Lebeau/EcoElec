"""Dimensionnement des réserves : schéma des deux familles de règles.

- `largest_outage` : incident dimensionnant, la perte du plus gros groupe ;
- `deviation_quantile` : règle statistique, couvrir presque tous les écarts constatés.

Exemple stylisé du coût d'opportunité : `load_example`, `dispatch_with_reserve`.
Position d'une seule centrale, à la hausse et à la baisse : `load_plant`, `position_steps`.
Puissance d'une centrale activée dans sa bande de réserve : `activation_path`.
"""

import highspy
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from pyelec import DATA_DIR
from pyelec.balancing_timeline import CAPACITY
from pyelec.palette import color
from pyelec.schema import TEXT, TEXT_LIGHT, _shade
from pyelec.svg import step

ALERT = "#dc2626"
# Tailles relatives des groupes du schéma, du plus gros au plus petit (illustratif)
UNITS = [(1.0, "nucleaire"), (0.86, "nucleaire"), (0.56, "nucleaire"), (0.3, "ccg"), (0.12, "tac")]


def _bare(ax):
    ax.grid(False)
    ax.set_xticks([])
    ax.set_yticks([])
    for side in ("left", "right", "top"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(TEXT_LIGHT)


def largest_outage(ax: plt.Axes) -> None:
    """Groupes du parc classés par taille : le plus gros fixe le besoin."""
    _bare(ax)
    for x, (size, plant) in enumerate(UNITS):
        c = color(plant)
        ax.bar(x, size, width=0.62, color=c if x == 0 else _shade(c, 0.6))
    with step(ax, 1):
        ax.axhline(1, color=CAPACITY, lw=2, ls="--")
        ax.text(len(UNITS) - 0.6, 1.04, "besoin", ha="right", va="bottom", color=CAPACITY,
                fontsize=13, fontweight="bold")  # fmt: skip
    ax.text(0, 0.5, "le plus\ngros\ngroupe", ha="center", va="center", color=TEXT, fontsize=11,
            linespacing=1.1)  # fmt: skip
    ax.set_xlabel("groupes du parc", color=TEXT_LIGHT, fontsize=12)
    ax.set_xlim(-0.5, len(UNITS) - 0.5)
    ax.set_ylim(0, 1.25)


def deviation_quantile(ax: plt.Axes) -> None:
    """Distribution des écarts passés : le besoin couvre 99 % des cas (allure illustrative).

    Étapes 2 et 3 : le schéma suit `largest_outage` sur la même slide."""
    _bare(ax)
    x = np.linspace(-3.4, 3.4, 400)
    y = np.exp(-(x**2) / 2)
    limit = 2.33  # quantile à 99 % de la loi normale
    ax.fill_between(x, y, color=_shade(TEXT_LIGHT, 0.75), lw=0)
    tail = x <= -limit
    ax.plot(x, y, color=TEXT_LIGHT, lw=1.5)
    ax.plot([0, 0], [0, 1], color=TEXT_LIGHT, lw=1)
    with step(ax, 2):
        ax.fill_between(x[tail], y[tail], color=ALERT, lw=0)
        ax.text(-limit - 0.25, 0.14, "1 % des cas", ha="right", va="bottom", color=ALERT,
                fontsize=11)  # fmt: skip
    with step(ax, 3):
        ax.plot([-limit, -limit], [0, 0.62], color=CAPACITY, lw=2, ls="--")
        ax.annotate("", (-limit, 0.55), (0, 0.55),
                    arrowprops={"arrowstyle": "<->", "color": CAPACITY, "lw": 2,
                                "shrinkA": 0, "shrinkB": 0})  # fmt: skip
        ax.text(-limit - 0.1, 0.66, "besoin\nà la hausse", ha="center", va="bottom",
                color=CAPACITY, fontsize=13, fontweight="bold", linespacing=1.05)  # fmt: skip
    ax.set_xlabel("manque de production    ←   écarts passés   →    excédent", color=TEXT_LIGHT,
                  fontsize=12)  # fmt: skip
    ax.set_xlim(-4.6, 3.4)
    ax.set_ylim(0, 1.15)


def load_example() -> tuple[pd.DataFrame, float, float]:
    """Parc de l'exemple (indexé par moyen), demande et besoin de réserve (GW)."""
    fleet = pd.read_csv(DATA_DIR / "exemple" / "reserve-parc.csv", index_col="moyen")
    need = pd.read_csv(DATA_DIR / "exemple" / "reserve-besoin.csv").iloc[0]
    return fleet, float(need["demande_gw"]), float(need["reserve_gw"])


def dispatch_with_reserve(
    fleet: pd.DataFrame, demand: float, reserve: float, unlimited: str | None = None
) -> tuple[pd.DataFrame, float, float]:
    """Production et réserve qui minimisent le coût, prix du spot et de la réserve.

    Réserve symétrique (même volume à la hausse et à la baisse) : `p + r` sous la capacité,
    `p - r` au-dessus de la puissance minimale, `r` sous la part `reserve_max_pct` de la
    capacité. La dernière unité de la liste peut démarrer en partie : à la fraction `x` de sa
    capacité, puissance minimale et réserve maximale sont réduites d'autant (relaxation
    continue d'un démarrage). `unlimited` : moyen libéré de sa limite de réserve.

    Renvoie le tableau (`production_gw`, `reserve_gw`), le prix du spot (€/MWh, dual de
    l'équilibre) et celui de la réserve (€/MW pour une heure, dual du besoin).
    """
    h = highspy.Highs()
    h.silent()
    power, held, cost = [], [], 0
    last = fleet.index[-1]
    for name, m in fleet.iterrows():
        cap = float(m["capacite_gw"])
        on = h.addVariable(0, 1) if name == last else 1
        p, r = h.addVariable(0, cap), h.addVariable(0, cap)
        h.addConstr(p + r - cap * on <= 0) if name == last else h.addConstr(p + r <= cap)
        floor = float(m["puissance_min_pct"]) / 100 * cap
        h.addConstr(p - r - floor * on >= 0) if name == last else h.addConstr(p - r >= floor)
        if name != unlimited:
            ceiling = float(m["reserve_max_pct"]) / 100 * cap
            h.addConstr(r - ceiling * on <= 0) if name == last else h.addConstr(r <= ceiling)
        power.append(p)
        held.append(r)
        cost += float(m["cout_variable"]) * p
    balance = h.addConstr(sum(power) == demand)
    need = h.addConstr(sum(held) >= reserve)
    h.minimize(cost)
    s = h.getSolution()
    result = pd.DataFrame(
        {
            "production_gw": [round(s.col_value[v.index], 6) + 0.0 for v in power],
            "reserve_gw": [round(s.col_value[v.index], 6) + 0.0 for v in held],
        },
        index=fleet.index,
    )
    return result, round(s.row_dual[balance.index], 6), round(s.row_dual[need.index], 6) + 0.0


def production_cost(fleet: pd.DataFrame, result: pd.DataFrame) -> float:
    """Coût de production (k€ pour une heure, avec des GW et des €/MWh)."""
    return float((fleet["cout_variable"] * result["production_gw"]).sum())


def allocation_steps(fleet: pd.DataFrame, demand: float, reserve: float) -> list[dict]:
    """Remplir le besoin de réserve pas à pas, en descendant le merit order depuis le marginal.

    Chaque moyen fournit au plus sa part `reserve_max_pct`. Le moyen marginal la prend sur sa
    marge. Un moyen moins cher doit baisser sa production d'autant, que le marginal reprend.
    Raisonnement à la main, qui retrouve `dispatch_with_reserve` quand le marginal a la
    marge de tout reprendre.

    Renvoie une étape par moyen sollicité, précédée de l'état sans réserve : `result`
    (`production_gw`, `reserve_gw`), `unit` (moyen ajouté, None au départ) et `filled` (GW).
    """
    result, _, _ = dispatch_with_reserve(fleet, demand, 0)
    running = result.index[result["production_gw"] > 0]
    marginal = max(running, key=lambda k: fleet.loc[k, "cout_variable"])
    order = sorted(running, key=lambda k: -fleet.loc[k, "cout_variable"])
    steps = [{"result": result.copy(), "unit": None, "filled": 0.0}]
    filled = 0.0
    for unit in order:
        if filled >= reserve:
            break
        r = min(
            fleet.loc[unit, "reserve_max_pct"] / 100 * fleet.loc[unit, "capacite_gw"],
            reserve - filled,
        )
        if unit != marginal:
            result.loc[unit, "production_gw"] -= r
            result.loc[marginal, "production_gw"] += r
        result.loc[unit, "reserve_gw"] = r
        filled += r
        steps.append({"result": result.copy(), "unit": unit, "filled": filled})
    return steps


def load_plant() -> pd.Series:
    """Centrale stylisée qui se met en position d'offrir de la réserve.

    Colonnes du fichier, plus `constructive_mw` : capacité constructive, rampe multipliée par
    le délai, dans la limite de la plage entre puissances minimale et maximale.
    """
    plant = pd.read_csv(DATA_DIR / "exemple" / "reserve-centrale.csv").iloc[0].astype(float)
    ramp = plant["rampe_pct_min"] / 100 * plant["puissance_max_mw"] * plant["delai_min"]
    room = plant["puissance_max_mw"] - plant["puissance_min_mw"]
    return pd.concat([plant, pd.Series({"constructive_mw": min(ramp, room)})])


def position_steps(plant: pd.Series, direction: str) -> list[dict]:
    """Se mettre en position d'offrir de la réserve, en quatre temps.

    `direction` : « hausse » (centrale rentable, au maximum sans réserve) ou « baisse »
    (centrale trop chère, à l'arrêt sans réserve). Chaque étape : `power` (MW produits),
    `target` (MW atteints si toute la capacité constructive est activée, None si elle n'est pas
    montrée), `feasible` (cible entre puissances minimale et maximale) et `cost` (€ pour une
    heure, None avant la dernière étape).
    """
    top, floor, r = (plant[k] for k in ("puissance_max_mw", "puissance_min_mw", "constructive_mw"))
    if direction == "hausse":
        start, blocked, ready, sign = top, top, top - r, 1
        cost = (plant["prix_spot"] - plant["cout_rentable"]) * (top - ready)
    else:
        start, blocked, ready, sign = 0.0, floor, floor + r, -1
        cost = (plant["cout_cher"] - plant["prix_spot"]) * ready
    steps = [{"power": start, "target": None, "feasible": False, "cost": None}]
    for power, shown in ((blocked, None), (ready, None), (ready, cost)):
        target = power + sign * r
        steps.append({"power": power, "target": target, "feasible": floor <= target <= top,
                      "cost": shown})  # fmt: skip
    return steps


def activation_path(plant: pd.Series, minutes: int = 60) -> pd.Series:
    """Puissance (MW) d'une centrale activée dans sa bande de réserve, par demi-minute.

    Programme : assez bas pour offrir toute la capacité constructive à la hausse. Le niveau
    d'activation, entre −1 et +1, est une somme de sinusoïdes : allure illustrative.
    """
    t = np.arange(0, minutes + 0.5, 0.5)
    level = sum(
        a * np.sin(2 * np.pi * t / period + phase)
        for a, period, phase in ((0.55, 37, 0), (0.28, 13, 0.6), (0.14, 5.3, 2))
    )
    band = plant["constructive_mw"]
    return pd.Series(plant["puissance_max_mw"] - band + band * level, index=t)
