"""Deux pays reliés par une interconnexion : flux, prix et rente de congestion.

Exemple illustratif (`data/exemple/interconnexion-*.csv`) : chaque pays a son merit
order et sa demande, l'interconnexion a une capacité d'échange. Le pays le moins cher
exporte jusqu'à ce que les prix s'égalisent ou que l'interconnexion sature.

- `load_fleet`, `load_cases` : moyens de production et cas de l'exemple ;
- `equilibrium` : flux, prix de chaque pays et rente de congestion d'un cas ;
- `two_zone_diagram` : les deux merit orders empilés, demandes et flux.
"""

import itertools
from dataclasses import dataclass

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyArrow, Rectangle

from pyelec.dispatch import number
from pyelec.paths import DATA_DIR
from pyelec.schema import ACCENTS, TEXT, _shade

ZONES = ("A", "B")
DEMAND = ACCENTS["consommation"]
FLOW = ACCENTS["transport"]
BLOCK = ACCENTS["production"]


def load_fleet() -> pd.DataFrame:
    """Moyens de production (`zone`, `moyen`, `capacite`, `cout_variable`), classés
    par pays puis par coût variable croissant."""
    fleet = pd.read_csv(DATA_DIR / "exemple" / "interconnexion-parc.csv")
    return fleet.sort_values(["zone", "cout_variable"], kind="stable").reset_index(drop=True)


def load_cases() -> pd.DataFrame:
    """Cas de l'exemple, indexés par `cas` : `demande_a`, `demande_b`, `capacite_echange`."""
    return pd.read_csv(DATA_DIR / "exemple" / "interconnexion-cas.csv").set_index("cas")


def _price(blocks: pd.DataFrame, quantity: float) -> float:
    """Prix d'un pays : coût variable du moyen marginal pour une production donnée.

    À la limite entre deux moyens, le moins cher, produisant à pleine capacité, fixe le prix.
    """
    cumulative = blocks["capacite"].cumsum()
    marginal = blocks[cumulative >= quantity - 1e-9]
    if marginal.empty:
        raise ValueError(f"production {quantity} supérieure à la capacité du pays")
    return float(marginal["cout_variable"].iloc[0])


@dataclass
class Equilibrium:
    """Équilibre de deux pays interconnectés. `flow` : flux de A vers B (négatif de B
    vers A). `rent` : rente de congestion, écart de prix fois flux."""

    flow: float
    price_a: float
    price_b: float
    capacity: float

    @property
    def saturated(self) -> bool:
        return self.capacity > 0 and abs(self.flow) >= self.capacity - 1e-9

    @property
    def rent(self) -> float:
        return abs(self.price_b - self.price_a) * abs(self.flow)


def equilibrium(
    fleet: pd.DataFrame, demand_a: float, demand_b: float, capacity: float
) -> Equilibrium:
    """Flux et prix d'équilibre de deux pays reliés par une interconnexion.

    Le pays le moins cher exporte tant que son prix reste inférieur à celui de l'autre,
    dans la limite de la capacité d'échange. Si plusieurs flux égalisent les prix
    (moyens de même coût de part et d'autre, tous deux marginaux), le coût total est le
    même pour tous : le flux retenu est le milieu de cet intervalle, pour la lisibilité.
    """
    blocks = {z: fleet[fleet["zone"] == z] for z in ZONES}
    demand = {"A": demand_a, "B": demand_b}
    if _price(blocks["A"], demand_a) <= _price(blocks["B"], demand_b):
        exporter, importer, sign = "A", "B", 1.0
    else:
        exporter, importer, sign = "B", "A", -1.0

    def gap(f: float) -> float:
        return _price(blocks[importer], demand[importer] - f) - _price(
            blocks[exporter], demand[exporter] + f
        )

    # Points où un prix change : limites entre moyens, vues depuis chaque pays.
    breaks = {0.0, capacity}
    for z, s in ((exporter, 1.0), (importer, -1.0)):
        for c in blocks[z]["capacite"].cumsum():
            f = s * (c - demand[z])
            if 0 < f < capacity:
                breaks.add(float(f))
    points = sorted(breaks)
    samples = points + [(a + b) / 2 for a, b in itertools.pairwise(points)]
    samples = sorted(f for f in samples if demand[importer] - f >= 0)
    flow = samples[-1]  # saturée (ou demande importatrice nulle) si l'écart reste positif
    equal = [f for f in samples if abs(gap(f)) < 1e-9]
    common = None
    if equal:
        flow = (min(equal) + max(equal)) / 2
    elif any(gap(f) < 0 for f in samples):
        # Les prix se croisent à la limite entre deux moyens d'un pays : ce pays produit
        # son moyen le moins cher à pleine capacité, le plus cher à zéro, et son prix
        # peut prendre toute valeur entre leurs coûts. Le prix commun est celui de l'autre.
        flow = min(f for f in samples if gap(f) < 0)
        before = _price(blocks[importer], demand[importer] - flow + 1e-6)
        if before != _price(blocks[importer], demand[importer] - flow):
            common = _price(blocks[exporter], demand[exporter] + flow)
        else:
            common = _price(blocks[importer], demand[importer] - flow)
    signed = sign * flow
    return Equilibrium(
        flow=signed,
        price_a=common if common is not None else _price(blocks["A"], demand_a + signed),
        price_b=common if common is not None else _price(blocks["B"], demand_b - signed),
        capacity=capacity,
    )


def _block_colors(fleet: pd.DataFrame) -> dict[float, tuple[str, str]]:
    """Teinte de chaque coût variable : du plus clair (moins cher) au plus foncé."""
    costs = sorted(fleet["cout_variable"].unique())
    n = max(len(costs) - 1, 1)
    return {
        # texte blanc sur les teintes les plus foncées, brun foncé ailleurs
        c: (_shade(BLOCK, 0.55 - 0.59 * k / n), "white" if k / n > 0.6 else _shade(BLOCK, -0.55))
        for k, c in enumerate(costs)
    }


def _block_label(ax, x, y, name, cost, color):
    """Étiquette d'un moyen sur une ligne : « A1 » écrit A avec l'indice 1 (les chiffres
    en indice Unicode manquent à la police des slides), puis le coût variable.
    Décalages en points : même rendu quelle que soit la hauteur de la figure."""
    kw = {"textcoords": "offset points", "va": "center", "color": color, "zorder": 6}
    ax.annotate(name[0], (x, y), xytext=(-29, 0), ha="right", fontsize=15, fontweight="bold", **kw)
    ax.annotate(name[1:], (x, y), xytext=(-29, -4), ha="left", fontsize=10.5, fontweight="bold",
                **kw)  # fmt: skip
    ax.annotate(f"{number(cost)} €/MWh", (x, y), xytext=(-15, 0), ha="left", fontsize=12, **kw)


def _label_height(y0: float, y1: float, lines: list[float]) -> float:
    """Hauteur de l'étiquette d'un moyen : milieu du plus grand intervalle du moyen
    que ne traverse aucune ligne de demande."""
    cuts = sorted([y0, y1, *(y for y in lines if y0 < y < y1)])
    low, high = max(itertools.pairwise(cuts), key=lambda pair: pair[1] - pair[0])
    return (low + high) / 2


def _demand_line(ax, x0, x1, y, text, side, dashed):
    ax.plot([x0, x1], [y, y], color=DEMAND, lw=2.4, ls=(0, (4, 3)) if dashed else "-", zorder=5)
    x, ha = (x0 - 0.12, "right") if side == "left" else (x1 + 0.12, "left")
    ax.text(x, y, text, ha=ha, va="center", color=DEMAND, fontsize=13, fontweight="bold")


def two_zone_diagram(ax: plt.Axes, fleet: pd.DataFrame, case: pd.Series) -> Equilibrium:
    """Merit orders des pays A et B empilés, demandes, flux et prix d'un cas.

    Demande initiale en tirets dès qu'il y a des échanges, demande augmentée de
    l'export (ou diminuée de l'import) en trait plein. Renvoie l'équilibre.
    """
    capacity = float(case["capacite_echange"])
    eq = equilibrium(fleet, case["demande_a"], case["demande_b"], capacity)
    colors = _block_colors(fleet)
    centers, width = {"A": 2.6, "B": 8.4}, 2.0
    top = fleet.groupby("zone")["capacite"].sum().max()
    traded = abs(eq.flow) > 1e-9
    lines = {
        "A": [case["demande_a"], case["demande_a"] + eq.flow],
        "B": [case["demande_b"], case["demande_b"] - eq.flow],
    }

    for z in ZONES:
        x0 = centers[z] - width / 2
        y = 0.0
        for row in fleet[fleet["zone"] == z].itertuples():
            fill, ink = colors[row.cout_variable]
            ax.add_patch(
                Rectangle((x0, y), width, row.capacite, fc=fill, ec="white", lw=2, zorder=2)
            )
            height = _label_height(y, y + row.capacite, lines[z])
            _block_label(ax, centers[z], height, row.moyen, row.cout_variable, ink)
            y += row.capacite
        ax.text(centers[z], top + 0.9, f"Pays {z}", ha="center", va="center", color=TEXT,
                fontsize=16, fontweight="bold")  # fmt: skip
        price = eq.price_a if z == "A" else eq.price_b
        ax.text(centers[z], -0.55, f"prix : {number(price)} €/MWh", ha="center", va="center",
                color=TEXT, fontsize=14, fontweight="bold")  # fmt: skip

    span = {z: (centers[z] - width / 2 - 0.25, centers[z] + width / 2 + 0.25) for z in ZONES}
    flow_text = "flux = K" if eq.saturated else "flux < K"
    for z, side, demand in (("A", "left", case["demande_a"]), ("B", "right", case["demande_b"])):
        _demand_line(ax, *span[z], demand, f"demande {z}", side, dashed=traded)
        if traded:
            signed = eq.flow if z == "A" else -eq.flow
            op = "+" if signed > 0 else "−"
            _demand_line(
                ax, *span[z], demand + signed, f"demande {z} {op} flux", side, dashed=False
            )

    middle = (centers["A"] + centers["B"]) / 2
    if capacity == 0:
        ax.text(middle, top + 0.9, "Pays isolés", ha="center", va="center", color=TEXT,
                fontsize=16, fontweight="bold")  # fmt: skip
    else:
        ax.text(middle, top + 0.9, "Interconnexion de capacité K", ha="center", va="center",
                color=TEXT, fontsize=15, fontweight="bold")  # fmt: skip
    if traded:
        direction = 1 if eq.flow > 0 else -1
        start = middle - direction * 1.3
        ax.add_patch(FancyArrow(start, top * 0.5, direction * 2.6, 0, width=0.32, head_width=0.75,
                                head_length=0.45, length_includes_head=True, color=FLOW, zorder=4))  # fmt: skip
        exporter, importer = ("A", "B") if direction > 0 else ("B", "A")
        ax.text(middle, top * 0.5 + 0.7, f"export de {exporter} vers {importer}", ha="center",
                va="bottom", color=FLOW, fontsize=13, fontweight="bold")  # fmt: skip
        ax.text(middle, top * 0.5 - 0.7, flow_text, ha="center", va="top", color=FLOW, fontsize=13,
                fontweight="bold")  # fmt: skip

    ax.set_xlim(-0.6, 11.6)
    ax.set_ylim(-1.0, top + 1.4)
    ax.axis("off")
    return eq
