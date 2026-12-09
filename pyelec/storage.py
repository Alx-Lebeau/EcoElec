"""Formation des prix avec un stockage : dispatch optimal sur quelques heures.

Exemple illustratif (`data/exemple/stockage-*.csv`) : deux moyens de production, un
effacement et une batterie (puissance, énergie, rendement aller-retour), sur douze
heures. Le dispatch minimise le coût total. Le prix de chaque heure est la variable
duale de l'équilibre offre-demande : le coût d'un MWh de consommation en plus.

- `load_case` : moyens, batterie et demande d'un cas ;
- `dispatch` : production, charge, décharge, état de charge et prix heure par heure ;
- `dispatch_figure` : empilement horaire, prix et état de charge (question ou réponse).
"""

from dataclasses import dataclass

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pulp
from matplotlib.patches import FancyBboxPatch
from matplotlib.ticker import MultipleLocator

from pyelec.dispatch import number
from pyelec.paths import DATA_DIR
from pyelec.schema import TEXT, TEXT_LIGHT, _shade

EXAMPLE = DATA_DIR / "exemple"

# Couleurs du cours antérieur dont vient l'exemple : production en jaune et en bleu,
# stockage en rose, effacement en hachures rouges sur fond blanc (ce n'est pas une
# production, mais de la consommation en moins).
COLORS = {
    "production-1": "#f8ca4d",
    "production-2": "#689cc9",
    "effacement": "#e8302a",
    "stockage": "#ff99cc",
}
HATCHED = {"effacement"}
LABELS = {
    "production-1": "Production 1",
    "production-2": "Production 2",
    "effacement": "Effacement",
    "stockage": "Stockage",
}
HIGHLIGHT = "#e4002b"  # rouge vif des cadres de la réponse, distinct des aires


@dataclass
class Battery:
    """Batterie : puissance de charge et de décharge (GW), énergie (GWh), rendement
    aller-retour, réparti également entre la charge et la décharge."""

    power: float
    energy: float
    efficiency: float

    @property
    def one_way(self) -> float:
        return self.efficiency**0.5


@dataclass
class Case:
    """Cas de l'exemple : moyens (`moyen`, `capacite` en GW, `cout_variable` en €/MWh)
    classés par coût, batterie et demande horaire (GW)."""

    name: str
    units: pd.DataFrame
    battery: Battery
    demand: pd.Series


def load_case(name: str) -> Case:
    """Cas `name` de l'exemple (`decharge-multiple`, `prix-decharge`, `prix-charge`)."""
    units = pd.read_csv(EXAMPLE / "stockage-moyens.csv")
    units = units[units["cas"] == name].drop(columns="cas")
    units = units.sort_values("cout_variable", kind="stable").reset_index(drop=True)
    battery = pd.read_csv(EXAMPLE / "stockage-batterie.csv").set_index("cas").loc[name]
    demand = pd.read_csv(EXAMPLE / "stockage-demande.csv").set_index("heure")[name]
    return Case(
        name,
        units,
        Battery(
            float(battery["puissance"]), float(battery["energie"]), float(battery["rendement"])
        ),
        demand.astype(float),
    )


def dispatch(case: Case) -> pd.DataFrame:
    """Dispatch de coût minimal, heure par heure (GW, GWh, €/MWh).

    Colonnes : une par moyen (production), `charge`, `decharge`, `etat_charge` (énergie
    stockée en début d'heure), `demande`, `prix`. État de charge cyclique : la batterie
    finit la période comme elle l'a commencée. Les pertes sont réparties entre la charge
    et la décharge (racine du rendement aller-retour de chaque côté).
    """
    hours = list(case.demand.index)
    b = case.battery
    problem = pulp.LpProblem("stockage", pulp.LpMinimize)
    production = {
        (u.moyen, t): problem.add_variable(f"p_{u.Index}_{t}", lowBound=0, upBound=u.capacite)
        for u in case.units.itertuples()
        for t in hours
    }
    charge = {t: problem.add_variable(f"c_{t}", lowBound=0, upBound=b.power) for t in hours}
    discharge = {t: problem.add_variable(f"d_{t}", lowBound=0, upBound=b.power) for t in hours}
    soc = {t: problem.add_variable(f"e_{t}", lowBound=0, upBound=b.energy) for t in hours}
    problem += pulp.lpSum(
        u.cout_variable * production[u.moyen, t] for u in case.units.itertuples() for t in hours
    )
    balance = {}
    for t in hours:
        balance[t] = (
            pulp.lpSum(production[u, t] for u in case.units["moyen"]) + discharge[t] - charge[t]
            == case.demand[t]
        )
        problem += balance[t], f"equilibre_{t}"
        previous = hours[hours.index(t) - 1]  # heure précédente, la dernière avant la première
        problem += (
            soc[t] == soc[previous] + b.one_way * charge[previous] - discharge[previous] / b.one_way
        )
    stats = problem.solve(pulp.HiGHS(msg=False))
    if stats.status != pulp.LpSolveStatus.Optimal:
        raise RuntimeError(f"dispatch du cas {case.name} : {stats.status.name}")
    duals = {c.name: c.pi for c in problem.constraints()}
    result = pd.DataFrame(index=pd.Index(hours, name="heure"))
    for u in case.units["moyen"]:
        result[u] = [production[u, t].value() for t in hours]
    result["charge"] = [charge[t].value() for t in hours]
    result["decharge"] = [discharge[t].value() for t in hours]
    result["etat_charge"] = [soc[t].value() for t in hours]
    result["demande"] = case.demand
    result["prix"] = [duals[f"equilibre_{t}"] for t in hours]
    return result.round(9) + 0.0  # pas de « -0 »


def parameters_html(case: Case) -> str:
    """Caractéristiques des moyens et de la batterie, en cartes HTML (classe
    `parametres-stockage`), une par élément, pastille à la couleur des figures. À
    afficher depuis une cellule `#| output: asis`."""
    cards = []
    for u in case.units.itertuples():
        verb = "activable" if u.moyen == "effacement" else "disponible"
        cost = "Coût d'activation" if u.moyen == "effacement" else "Coût variable"
        cards.append((u.moyen, f"Puissance {verb} : {number(u.capacite, 1 if u.capacite % 1 else 0)} GW",
                      f"{cost} : {number(u.cout_variable)} €/MWh"))  # fmt: skip
    b = case.battery
    cards.append(("stockage", f"Puissance / énergie : {number(b.power)} GW / {number(b.energy)} GWh",
                  f"Rendement : {number(b.efficiency * 100)} %"))  # fmt: skip
    html = "".join(
        f'<div class="carte"><span class="pastille" style="background:{_swatch(key)}"></span>'
        f"<strong>{LABELS[key]}</strong><br>{line1}<br>{line2}</div>"
        for key, line1, line2 in cards
    )
    return f'<div class="parametres-stockage">{html}</div>'


def _swatch(key: str) -> str:
    """Fond CSS de la pastille d'un élément : aplat, ou hachures pour l'effacement."""
    c = COLORS[key]
    if key in HATCHED:
        return f"repeating-linear-gradient(-45deg, {c} 0 2px, white 2px 4px); box-shadow: inset 0 0 0 1px {c}"
    return c


def _fill(ax, x, low, high, key: str) -> None:
    """Aire en escalier d'un élément : aplat, ou hachures sur fond blanc."""
    if key in HATCHED:
        with plt.rc_context({"hatch.linewidth": 1.4, "hatch.color": COLORS[key]}):
            ax.fill_between(x, low, high, step="post", facecolor="white", edgecolor=COLORS[key],
                            hatch="////", lw=0)  # fmt: skip
    else:
        ax.fill_between(x, low, high, step="post", color=COLORS[key], lw=0)


def _steps(values) -> tuple[np.ndarray, np.ndarray]:
    """Abscisses et ordonnées d'une courbe en escalier, une marche par heure [t, t+1]."""
    v = np.asarray(values, dtype=float)
    return np.arange(len(v) + 1), np.append(v, v[-1])


def dispatch_figure(
    case: Case,
    result: pd.DataFrame,
    answer: bool = True,
    highlights: tuple[tuple[str, float, float, float, float], ...] = (),
) -> plt.Figure:
    """Empilement horaire, prix et état de charge du stockage, sur trois panneaux.

    Sans `answer`, la question : la seule demande brute, mêmes axes que la réponse
    (figures superposables, à révéler l'une après l'autre). `highlights` : cadres à
    tracer, `(panneau, heure début, heure fin, bas, haut)`, panneau parmi `puissance`,
    `prix`, `stock`. Fond opaque, pour masquer la figure précédente.
    """
    fig, axes = plt.subplots(3, 1, figsize=(6.8, 5.2), sharex=True,
                             gridspec_kw={"height_ratios": [1.6, 1.1, 0.8], "hspace": 0.35})  # fmt: skip
    fig.patch.set_facecolor("white")
    panels = dict(zip(("puissance", "prix", "stock"), axes, strict=True))
    hours = len(result)
    x, demand = _steps(result["demande"])
    ax = panels["puissance"]
    if answer:
        bottom = np.zeros(hours + 1)
        for key in [*case.units["moyen"], "decharge"]:
            _, v = _steps(result[key])
            _fill(ax, x, bottom, bottom + v, "stockage" if key == "decharge" else key)
            bottom = bottom + v
        _, charge = _steps(result["charge"])
        _fill(ax, x, 0, -charge, "stockage")
        ax.step(
            x,
            demand + charge,
            where="post",
            color=TEXT,
            lw=1.8,
            zorder=3,
            label="demande avec charge",
        )
    ax.step(
        x,
        demand,
        where="post",
        color=TEXT,
        lw=1.4,
        ls=(0, (1.5, 1.5)),
        zorder=3,
        label="demande brute",
    )
    low = -case.battery.power - 0.5
    ax.set_ylim(low, (result["demande"] + case.battery.power).max() + 0.8)
    ax.yaxis.set_major_locator(MultipleLocator(2))
    ax.yaxis.set_minor_locator(MultipleLocator(1))
    ax.axhline(0, color=TEXT_LIGHT, lw=0.6)
    ax.set_ylabel("GW")

    ax = panels["prix"]
    costs = case.units["cout_variable"]
    for u in case.units.itertuples():
        ax.axhline(u.cout_variable, color=_shade(COLORS[u.moyen], -0.25), lw=1.2, zorder=2.8)
    if answer:
        _, price = _steps(result["prix"])
        ax.step(x, price, where="post", color=TEXT, lw=1.8, zorder=3)
    ax.set_ylim(costs.min() - 8, costs.max() + 8)
    ax.yaxis.set_major_locator(MultipleLocator(10))
    ax.yaxis.set_minor_locator(MultipleLocator(5))
    ax.set_ylabel("€/MWh")

    ax = panels["stock"]
    ax.axhline(case.battery.energy, color=TEXT_LIGHT, lw=1, ls=(0, (1.5, 1.5)))
    if answer:
        _, soc = _steps(result["etat_charge"])
        ax.step(x, soc, where="post", color=TEXT, lw=1.8, zorder=3)
    ax.set_ylim(-0.1 * case.battery.energy, case.battery.energy * 1.25)
    ax.yaxis.set_major_locator(MultipleLocator(case.battery.energy / 2))
    ax.yaxis.set_minor_locator(MultipleLocator(case.battery.energy / 10))
    ax.set_ylabel("GWh")
    ax.set_xlabel("heure", color=TEXT_LIGHT, fontsize=10, loc="right")

    titles = {"puissance": "Production et consommation", "prix": "Prix", "stock": "Énergie stockée"}
    for key, ax in panels.items():
        ax.set_title(titles[key], fontsize=11, color=TEXT, loc="left", fontweight="bold", pad=3)
        ax.set_xlim(0, hours)
        ax.set_xticks(range(0, hours + 1, 2))
        ax.xaxis.set_minor_locator(MultipleLocator(1))
        # Grille par-dessus les aires (lecture des valeurs), sous les courbes : une
        # ligne par heure et par graduation mineure, plus marquée aux graduations.
        ax.set_axisbelow(False)
        ax.grid(which="major", color=TEXT, alpha=0.28, lw=0.7)
        ax.grid(which="minor", color=TEXT, alpha=0.14, lw=0.6)
        ax.tick_params(which="minor", length=2)
        ax.tick_params(colors=TEXT_LIGHT, labelsize=10)
        ax.yaxis.label.set_color(TEXT_LIGHT)
    handles, labels = panels["puissance"].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.0), ncol=2,
               fontsize=10, frameon=False, handlelength=2.2)  # fmt: skip
    fig.subplots_adjust(top=0.95, bottom=0.17)
    for key, t0, t1, y0, y1 in highlights:
        panels[key].add_patch(FancyBboxPatch(
            (t0, y0), t1 - t0, y1 - y0, boxstyle="round,pad=0.08,rounding_size=0.2",
            fc="none", ec=HIGHLIGHT, lw=3, zorder=6, clip_on=False))  # fmt: skip
    return fig


def hours_where(values: pd.Series) -> tuple[int, int]:
    """Première heure et fin de la dernière heure où `values` est non nul (cadres)."""
    active = values.index[values.abs() > 1e-6]
    return int(active.min()), int(active.max()) + 1
