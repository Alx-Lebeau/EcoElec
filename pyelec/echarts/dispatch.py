"""Graphiques ECharts du court terme : coûts variables, merit order, équilibre, bourse.

Mêmes calculs et mêmes figures que `pyelec.dispatch` et `pyelec.bourse`
(versions matplotlib du poly et des TP).
"""

import pandas as pd

from pyelec.bourse import BUY, SELL, clear
from pyelec.dispatch import (
    ALERT,
    CO2,
    CONSUMER,
    DEMAND,
    PRODUCER,
    VOM,
    demand_model,
    low_co2_period,
    merit_order,
    short_label,
    solve_equilibrium,
    spaced_ticks,
)
from pyelec.echarts.core import (
    FONT,
    NNBSP,
    SIZE,
    SIZE_AXIS,
    TEXT,
    TEXT_LIGHT,
    _base,
    _title,
    animate,
    axis,
    box,
    boxes,
    fr,
    line,
    marks,
    segment,
    segments,
    stage,
    texts,
    tooltip,
)
from pyelec.palette import SECTOR_COLORS, SECTOR_LABELS, color, label
from pyelec.schema import ACCENTS, _shade

EUR_MWH = f"{NNBSP}€/MWh"


def _x_ticks(values, labels=None, size: int = SIZE_AXIS, grid: int = 0) -> list[dict]:
    """Graduations libres sous l'axe des abscisses (ordonnée 0)."""
    labels = labels or [fr(v) for v in values]
    return [
        {
            "x": v,
            "y": 0,
            "text": t,
            "pos": "bottom",
            "color": TEXT_LIGHT,
            "size": size,
            "bold": False,
        }
        for v, t in zip(values, labels, strict=True)
    ]


def _y_ticks(values, labels=None, colors=None, size: int = SIZE_AXIS) -> list[dict]:
    """Graduations libres à gauche de l'axe des ordonnées (abscisse 0)."""
    labels = labels or [fr(v) for v in values]
    colors = colors or [TEXT_LIGHT] * len(values)
    return [
        {"x": 0, "y": v, "text": t, "pos": "left", "color": c, "size": size, "bold": False}
        for v, t, c in zip(values, labels, colors, strict=True)
    ]


def _steps(
    ordered: pd.DataFrame, start: str, end: str, value: str, name: str, unit: str, labels=None
) -> list[list[dict]]:
    """Paliers d'une courbe d'offre, un groupe de séries par palier : aire qui monte,
    trait épais, raccord vertical au palier précédent et nom (`labels`, un par palier).

    `core.stage` fait entrer les groupes l'un après l'autre, dans l'ordre du merit order.
    """
    groups, previous = [], None
    for i, row in enumerate(ordered.itertuples()):
        f = row.filiere
        x0, x1, y = getattr(row, start), getattr(row, end), getattr(row, value)
        tip = (
            f"<b>{getattr(row, name)}</b><br>{fr(x1 - x0, 1 if x1 - x0 < 20 else 0)}{NNBSP}{unit}"
            f" à {fr(y)}{EUR_MWH}"
        )
        group = [
            boxes([box(x0, x1, 0, y, color(f), 0.3, tip)], enter="monte"),
            line([[x0, y], [x1, y]], color(f), 4, z=4),
        ]
        if previous is not None:
            y0 = getattr(previous, value)
            group.append(segments([segment(x0, y0, x0, y, TEXT_LIGHT, 1.2)], z=3))
        if labels:
            group.append(texts([labels[i]]))
        groups.append(group)
        previous = row
    return groups


def _step_labels(ordered: pd.DataFrame, cap: float, left: float, short: bool = False) -> list[dict]:
    """Noms des paliers : au milieu des larges, au bout des étroits, le premier contre l'axe.

    Un palier au même coût que le précédent (deux filières à coût nul) a son nom une
    ligne plus haut, aligné sur celui du précédent. `left` : abscisse du nom du premier
    palier. `short` : noms sans précision de palier (`dispatch.short_label`).
    """
    labels, rank = [], 0
    for i, row in enumerate(ordered.itertuples()):
        same = i > 0 and row.cout_variable == ordered["cout_variable"].iloc[i - 1]
        rank = rank + 1 if same else 0
        narrow = row.capacite < 0.2 * cap
        if not same:
            x, align = (row.fin, "right") if narrow else ((row.debut + row.fin) / 2, "center")
            if row.debut == 0:
                x, align = left, "left"
        labels.append(
            {
                "x": x,
                "y": row.cout_variable,
                "text": short_label(row.filiere) if short else row.nom,
                "pos": "top",
                "align": align,
                "offset": [0, -round(SIZE * 1.2) * rank],
                "color": _shade(color(row.filiere), -0.3),
            }
        )
    return labels


# ---------------------------------------------------------------------------
# Coût variable des centrales au gaz


def gas_cost_option(costs: pd.DataFrame, play: bool = True) -> dict:
    """Coût variable des CCG et des TAC décomposé : gaz, CO₂, VOM (barres empilées).

    `costs` : `pyelec.dispatch.gas_plant_costs`. Comme `dispatch.gas_cost_breakdown`.
    Les composantes s'ajoutent l'une après l'autre, dans l'ordre de la formule (`play`).
    """
    parts = [("gaz", "Gaz", color("gaz")), ("co2", "CO₂", CO2), ("vom", "VOM", VOM)]
    plants = list(reversed(costs.index))  # de bas en haut
    top = plants[-1]
    series = []
    for col, name, c in parts:
        data = []
        for plant in plants:
            v = float(costs.loc[plant, col])
            if v > 8:
                lab = {
                    "show": True,
                    "position": "inside",
                    "formatter": f"{name}\n{fr(v)}",
                    "color": "#fff",
                    "fontWeight": "bold",
                    "fontSize": SIZE,
                    "lineHeight": 22,
                }
            elif plant == top:
                lab = {
                    "show": True,
                    "position": "top",
                    "formatter": f"{name} : {fr(v, 1)}",
                    "color": TEXT_LIGHT,
                    "fontSize": SIZE_AXIS,
                    "distance": 4,
                }
            else:
                lab = {"show": False}
            data.append(
                {
                    "value": round(v, 2),
                    "label": lab,
                    "tip": f"<b>{label(plant)}</b>, {name.lower() if name != 'VOM' else name}"
                    f" : {fr(v, 1)}{EUR_MWH}",
                }
            )
        series.append(
            animate(
                {
                    "type": "bar",
                    "name": name,
                    "stack": "cout",
                    "barWidth": "52%",
                    "itemStyle": {"color": c, "borderColor": "#fff", "borderWidth": 1.5},
                    "data": data,
                },
                len(series) * 700 if play else None,
                700,
            )
        )
    totals = [
        {
            "x": float(costs.loc[p, "total"]),
            "y": label(p),
            "text": f"{fr(costs.loc[p, 'total'])}{EUR_MWH}",
            "pos": "right",
            "size": 21,
            "distance": 10,
        }
        for p in plants
    ]
    series.append(animate(texts(totals), len(series) * 700 if play else None))
    return _base(
        grid={"left": 70, "right": 20, "top": 34, "bottom": 6},
        xAxis=axis(max=round(float(costs["total"].max()) * 1.35), show=False),
        yAxis=axis(
            "category",
            data=[label(p) for p in plants],
            split=False,
            axisLine={"show": False},
            axisLabel={"color": TEXT, "fontSize": 21},
        ),
        tooltip=tooltip(),
        series=series,
    )


# ---------------------------------------------------------------------------
# Prix du gaz et du CO₂


def fuel_prices_option(gas: pd.Series, co2: pd.Series, start: str = "2019") -> dict:
    """Prix mensuel du gaz (TTF) depuis `start`, prix trimestriel du CO₂ sur toute la série.

    Comme `dispatch.fuel_prices`. Infobulle : valeur du mois ou du trimestre.
    """
    gas = gas[gas.index >= start]
    peak = gas.idxmax()
    first, last = low_co2_period(co2)
    middle = first + (last - first) / 2

    def points(s: pd.Series) -> list:
        return [[d.strftime("%Y-%m-%d"), round(float(v), 1)] for d, v in s.items()]

    return _base(
        title=[
            _title("Gaz au TTF (€/MWh PCS, moyenne mensuelle)", 50, 0, 20),
            _title("Quota de CO₂ (€/t, moyenne trimestrielle)", "60%", 0, 20),
        ],
        grid=[
            {"left": 50, "right": "44%", "top": 44, "bottom": 30},
            {"left": "62%", "right": 14, "top": 44, "bottom": 30},
        ],
        xAxis=[
            axis(
                grid=g,
                kind="time",
                split=False,
                axisLabel={"formatter": "{yyyy}", "hideOverlap": True},
            )
            for g in (0, 1)
        ],
        yAxis=[
            axis(grid=0, max=round(float(gas.max()) * 1.1), axisLine={"show": False}),
            axis(grid=1, max=round(float(co2.max()) * 1.15), axisLine={"show": False}),
        ],
        tooltip=tooltip("axis"),
        series=[
            line(
                points(gas),
                color("gaz"),
                2.5,
                name="Gaz au TTF",
                area_to=0,
                area_opacity=0.15,
                tooltip="fn:eur-mwh",
            ),
            line(
                points(co2),
                CO2,
                2.5,
                name="Quota de CO₂",
                grid=1,
                area_to=0,
                area_opacity=0.15,
                tooltip="fn:eur-t",
            ),
            texts(
                [
                    {
                        "x": peak.strftime("%Y-%m-%d"),
                        "y": float(gas.max()),
                        "text": f"{fr(gas.max())}{EUR_MWH}\n({peak.year})",
                        "pos": "left",
                        "align": "right",
                        "valign": "top",
                        "bold": False,
                        "offset": [-6, 4],
                    }
                ]
            ),
            texts(
                [
                    {
                        "x": middle.strftime("%Y-%m-%d"),
                        "y": 14,
                        "text": f"sous 10{NNBSP}€/t\n({first.year}-{last.year})",
                        "pos": "top",
                        "bold": False,
                    }
                ],
                grid=1,
            ),
        ],
    )


# ---------------------------------------------------------------------------
# Merit order et équilibre


def supply_curve_option(fleet: pd.DataFrame, play=True, demand: float | None = None) -> dict:
    """Merit order : filières classées par coût variable croissant, en paliers.

    Comme `dispatch.supply_curve`. Infobulle : capacité et coût variable du palier.
    Les paliers entrent un par un, par coût croissant, puis la capacité du parc.
    `demand` (GW) : demande inélastique, et prix qu'elle fixe.
    `play` : phases animées (`core.stage`) parmi « paliers », « capacite », « demande ».
    """
    ordered = merit_order(fleet).assign(nom=lambda d: d["filiere"].map(label))
    cap = float(ordered["fin"].iloc[-1])
    top = float(ordered["cout_variable"].max()) * 1.3
    labels = _step_labels(ordered, cap, cap * 0.005)
    ticks = _x_ticks(spaced_ticks(ordered["fin"], 0.06 * cap)) + _y_ticks(ordered["cout_variable"])
    capacity = {
        "x": cap,
        "y": top,
        "text": "capacité\ndu parc",
        "pos": "right",
        "valign": "top",
        "bold": False,
        "size": SIZE_AXIS,
    }
    equilibrium = []
    if demand is not None:
        price = float(ordered.loc[ordered["fin"] >= demand, "cout_variable"].iloc[0])
        guides = [
            segment(demand, 0, demand, top, DEMAND, 2.5),
            segment(0, price, demand, price, TEXT_LIGHT, 1.6, "dotted"),
        ]
        name = {"x": demand, "y": top, "text": "demande", "pos": "left", "color": DEMAND}
        equilibrium = [[segments(guides), texts([name]), marks([[demand, price]])]]
    return _base(
        grid={"left": 74, "right": 20, "top": 16, "bottom": 66},
        xAxis=axis(
            name="Puissance (GW)",
            name_gap=40,
            min=0,
            max=round(cap * 1.2),
            labels=False,
            split=False,
        ),
        yAxis=axis(
            name="Coût variable (€/MWh)",
            name_gap=50,
            min=0,
            max=round(top * 1.02),
            labels=False,
            split=False,
        ),
        tooltip=tooltip(),
        series=[
            *stage(
                [
                    (
                        "paliers",
                        _steps(ordered, "debut", "fin", "cout_variable", "nom", "GW", labels),
                        450,
                    ),
                    (
                        "capacite",
                        [
                            [
                                segments([segment(cap, 0, cap, top, TEXT, 1.5, [4, 3])]),
                                texts([capacity]),
                            ]
                        ],
                        0,
                    ),
                    ("demande", equilibrium, 0),
                ],
                play,
            ),
            texts(ticks),
        ],
    )


def equilibrium_option(
    fleet: pd.DataFrame,
    demand: pd.Series,
    surplus: bool = False,
    voll_label: str = "VOLL",
    play=True,
) -> dict:
    """Offre en paliers, demande à la VOLL (axe des prix interrompu), prix d'équilibre,
    surplus éventuels et énergie non distribuée.

    Comme `dispatch.equilibrium`. L'équilibre se calcule par `dispatch.solve_equilibrium`.
    Le graphique se construit dans l'ordre du raisonnement : les paliers par coût
    croissant, la demande, le prix (et l'énergie non distribuée), puis les surplus.
    `play` : phases animées (`core.stage`) parmi « parc », « demande », « prix »,
    « surplus » ; les autres, déjà vues sur une slide précédente, sont dessinées d'emblée.
    """
    m = demand_model(fleet, demand)
    eq = solve_equilibrium(fleet, demand)
    ordered = m.ordered.assign(nom=lambda d: d["filiere"].map(label))
    xmax = max(m.cap, m.q_rigid + m.width) * 1.06
    ymax = m.voll * 1.12
    gap = m.cmax * 0.08
    labels = None if surplus else _step_labels(ordered, m.cap, xmax * 0.005, short=True)
    parc = _steps(ordered, "debut", "fin", "cout_variable", "nom", "GW", labels)

    demand_line = [[0, m.voll], [m.q_rigid, m.voll], [m.q_rigid + m.width, 0]]
    demande = [
        line(demand_line, DEMAND, 3, z=5),
        texts(
            [
                {
                    "x": m.q_rigid * 0.04,
                    "y": m.voll + m.cmax * 0.05,
                    "text": "demande",
                    "pos": "right",
                    "valign": "bottom",
                    "color": DEMAND,
                    "size": 21,
                }
            ],
            z=11,
        ),
    ]

    # Axe interrompu entre l'échelle réelle et la VOLL, graduations : dessinés d'emblée
    breaks = [
        segment(-xmax * 0.012, y - gap * 0.3, xmax * 0.012, y + gap * 0.3, TEXT, 1.3)
        for y in (m.y_break, m.y_break + gap)
    ]
    ticks = [c for c in ordered["cout_variable"] if c > 0]
    fixed = [
        animate(boxes([box(-xmax * 0.002, xmax, m.y_break, m.y_break + gap, "#fff")], z=6), None),
        segments(breaks, z=7),
        animate(
            texts(
                _y_ticks(
                    [*ticks, m.voll],
                    [*(fr(c) for c in ticks), voll_label],
                    [TEXT_LIGHT] * len(ticks) + [DEMAND],
                ),
                z=11,
            ),
            None,
        ),
    ]

    # Point d'équilibre et prix
    marks_ = [
        segment(eq.quantity, 0, eq.quantity, eq.price, TEXT_LIGHT, 1.3, "dotted"),
        segment(0, eq.price, eq.quantity, eq.price, TEXT, 1.3, [5, 4]),
    ]
    notes = [{"x": eq.quantity, "y": 0, "text": "q*", "pos": "bottom", "size": 21}]
    if eq.price < m.y_break:
        notes.append(
            {
                "x": xmax * 0.01,
                "y": eq.price + m.cmax * 0.03,
                "text": "p*",
                "pos": "right",
                "valign": "bottom",
                "size": 22,
            }
        )
    else:
        notes.append(
            {
                "x": eq.quantity - xmax * 0.015,
                "y": eq.price + m.cmax * 0.04,
                "text": f"p* = {voll_label}",
                "pos": "left",
                "valign": "bottom",
                "size": 22,
            }
        )
    if eq.unserved > 0:
        y = m.voll * 0.93
        marks_.append(
            segment(
                m.cap, ordered["cout_variable"].iloc[-1], m.cap, m.voll * 1.08, TEXT, 1.5, [4, 3]
            )
        )
        marks_.append(segment(m.cap, y, m.q_rigid, y, ALERT, 2, arrow="deux"))
        notes.append(
            {
                "x": (m.cap + m.q_rigid) / 2,
                "y": y - m.cmax * 0.06,
                "text": "énergie non\ndistribuée",
                "pos": "bottom",
                "color": ALERT,
                "bg": "#fff",
            }
        )
    price_tip = f"<b>Équilibre</b><br>q* : {fr(eq.quantity, 1)}{NNBSP}GW<br>" + (
        f"p* : {fr(eq.price)}{EUR_MWH} ({label(eq.marginal)} marginal)"
        if not eq.scarcity
        else f"p* : {voll_label}, fixé par la demande"
    )
    prix = [
        segments(marks_, z=7),
        marks([[eq.quantity, eq.price]], TEXT, 12, tips=[price_tip]),
        texts(notes, z=11),
    ]
    phases = [("parc", parc, 450), ("demande", [demande], 0), ("prix", [prix], 0)]

    if surplus:
        q = [0.0, min(m.q_rigid, eq.quantity), eq.quantity]
        prod = [
            box(r.debut, min(r.fin, eq.quantity), r.cout_variable, eq.price, PRODUCER)
            for r in ordered.itertuples()
            if min(r.fin, eq.quantity) > r.debut and r.cout_variable < eq.price
        ]
        consumers = [
            line(
                [[x, round(float(m.price(x)), 2)] for x in q],
                CONSUMER,
                0,
                area_to=eq.price,
                area_color=CONSUMER,
                z=0,
            ),
            texts(
                [
                    {
                        "x": eq.quantity * 0.35,
                        "y": (eq.price + m.y_break) / 2,
                        "text": "surplus des\nconsommateurs",
                        "color": _shade(DEMAND, -0.35),
                        "bg": CONSUMER,
                    }
                ],
                z=11,
            ),
        ]
        producers = [
            boxes(prod, z=0, enter="fondu"),
            texts(
                [
                    {
                        "x": eq.quantity * 0.6,
                        "y": eq.price * 0.55,
                        "text": "surplus des\nproducteurs",
                        "color": _shade(ACCENTS["production"], -0.45),
                    }
                ],
                z=11,
            ),
        ]
        phases.append(("surplus", [consumers, producers], 900))
    return _base(
        grid={"left": 70, "right": 20, "top": 16, "bottom": 36},
        xAxis=axis(min=0, max=round(xmax, 1), labels=False, split=False),
        yAxis=axis(name="€/MWh", name_gap=52, min=0, max=round(ymax, 1), labels=False, split=False),
        tooltip=tooltip(),
        series=[*stage(phases, play), *fixed],
    )


# ---------------------------------------------------------------------------
# VOLL par secteur


def voll_option(sectors: pd.Series, voll: float) -> dict:
    """VOLL sectorielles et VOLL retenue (`voll`, €/MWh), en k€/MWh, barres horizontales.

    Comme `dispatch.voll_by_sector`. Infobulle : valeur de la barre.
    """
    voll_k = voll / 1000
    names = [SECTOR_LABELS[s] for s in sectors.index] + ["VOLL retenue"]
    colors = [SECTOR_COLORS[s] for s in sectors.index] + [DEMAND]
    values = [float(v) for v in sectors] + [voll_k]
    return _base(
        grid={"left": 150, "right": 40, "top": 10, "bottom": 50},
        xAxis=axis(
            name="k€/MWh", name_gap=32, max=round(max(values) * 1.12), axisLine={"show": False}
        ),
        yAxis=axis(
            "category",
            data=names,
            split=False,
            inverse=True,
            axisLabel={"color": TEXT, "fontSize": SIZE},
        ),
        tooltip=tooltip("item"),
        series=[
            {
                "type": "bar",
                "name": "VOLL",
                "barWidth": "62%",
                "tooltip": {"valueFormatter": "fn:keur-mwh"},
                "label": {
                    "show": True,
                    "position": "right",
                    "formatter": "fn:entier",
                    "color": TEXT,
                    "fontWeight": "bold",
                    "fontSize": SIZE,
                },
                "data": [
                    {"value": v, "itemStyle": {"color": c}}
                    for v, c in zip(values, colors, strict=True)
                ],
                "markLine": {
                    "silent": True,
                    "symbol": "none",
                    "label": {"show": False},
                    "lineStyle": {"color": DEMAND, "type": [5, 4], "width": 1.3},
                    "data": [{"xAxis": voll_k}],
                },
            }
        ],
    )


# ---------------------------------------------------------------------------
# Bourse


def _card(x: int, y: int, w: int, h: int, row, c: str) -> dict:
    verb, limit = ("achète", "max") if row.sens == "achat" else ("vend", "min")
    style = {"font": f"{SIZE_AXIS}px {FONT}", "fill": TEXT}
    return {
        "type": "group",
        "left": x,
        "top": y,
        "children": [
            {
                "type": "rect",
                "shape": {"width": w, "height": h},
                "style": {"fill": _shade(c, 0.88), "stroke": c, "lineWidth": 1.5},
            },
            {
                "type": "text",
                "x": 12,
                "y": h / 2,
                "style": {
                    "text": row.ordre,
                    "font": f"bold {SIZE}px {FONT}",
                    "fill": _shade(c, -0.35),
                    "verticalAlign": "middle",
                },
            },
            {
                "type": "text",
                "x": 56,
                "y": h * 0.3,
                "style": {
                    **style,
                    "text": f"{verb} {fr(row.volume)}{NNBSP}MW",
                    "verticalAlign": "middle",
                },
            },
            {
                "type": "text",
                "x": 56,
                "y": h * 0.7,
                "style": {
                    **style,
                    "text": f"prix {limit} {fr(row.prix_limite)}{EUR_MWH}",
                    "verticalAlign": "middle",
                },
            },
        ],
    }


def exchange_option(orders: pd.DataFrame) -> dict:
    """Des ordres élémentaires aux deux courbes de l'enchère, et leur croisement.

    Comme `bourse.exchange_overview` : à gauche chaque ordre, à droite les courbes
    d'achat (prix décroissant) et de vente (prix croissant). Le prix se calcule par
    `bourse.clear`.
    """
    buy = orders[orders["sens"] == "achat"]
    sell = orders[orders["sens"] == "vente"]
    w, h, gap = 262, 66, 14
    graphic = []
    for col, (side, c, title) in enumerate(
        ((buy, BUY, "Ordres d'achat"), (sell, SELL, "Ordres de vente"))
    ):
        x = col * (w + 24)
        graphic.append(
            {
                "type": "text",
                "left": x + w / 2 - 70,
                "top": 6,
                "style": {"text": title, "font": f"bold {SIZE}px {FONT}", "fill": c},
            }
        )
        for k, row in enumerate(side.itertuples()):
            graphic.append(_card(x, 40 + k * (h + gap), w, h, row, c))

    price, volume = clear(orders)
    series, notes = [], []
    for side, c, descending in ((buy, BUY, True), (sell, SELL, False)):
        side = side.sort_values("prix_limite", ascending=not descending)
        x0, points = 0.0, []
        for row in side.itertuples():
            x1 = x0 + row.volume
            points += [[x0, row.prix_limite], [x1, row.prix_limite]]
            notes.append(
                {
                    "x": (x0 + x1) / 2,
                    "y": row.prix_limite,
                    "text": row.ordre,
                    "pos": "top",
                    "color": _shade(c, -0.3),
                    "size": SIZE_AXIS,
                }
            )
            x0 = x1
        name = "Courbe d'achat" if descending else "Courbe de vente"
        series.append(line(points, c, 3, name=name, z=3))
    total = float(max(buy["volume"].sum(), sell["volume"].sum()))
    ymax = float(orders["prix_limite"].max()) * 1.15
    prices = sorted(orders["prix_limite"].unique())
    notes += _y_ticks(prices)
    notes += _x_ticks([volume], [f"{fr(volume)}{NNBSP}MW\néchangés"])
    notes.append(
        {"x": total * 1.02, "y": price, "text": f"prix : {fr(price)}{EUR_MWH}", "pos": "right"}
    )
    tip = f"<b>Enchère</b><br>prix : {fr(price)}{EUR_MWH}<br>volume : {fr(volume)}{NNBSP}MW"
    series += [
        segments(
            [
                segment(0, price, volume, price, TEXT, 1.3, [5, 4]),
                segment(volume, 0, volume, price, TEXT_LIGHT, 1.3, "dotted"),
            ]
        ),
        marks([[volume, price]], TEXT, 12, tips=[tip]),
        texts(notes),
    ]
    return _base(
        graphic=graphic,
        grid={"left": 2 * w + 24 + 110, "right": 20, "top": 20, "bottom": 52},
        xAxis=axis(min=0, max=round(total * 1.5), labels=False, split=False),
        yAxis=axis(min=-5, max=round(ymax), labels=False, split=False, name="€/MWh", name_gap=46),
        tooltip=tooltip(),
        series=series,
    )


def portfolio_option(
    assets: pd.DataFrame, demand: float | None = None, answer: bool = False, play=True
) -> dict:
    """Coût variable du portefeuille en paliers, et la demande des clients s'il y en a.

    Comme `bourse.portfolio_offer`. Avec `answer`, les flèches de la réponse.
    `play` : phases animées (`core.stage`) parmi « parc », « demande », « reponse » :
    une slide qui reprend le graphique de la précédente n'anime que ce qu'elle ajoute.
    """
    total = float(assets["puissance"].sum())
    top = float(assets["cout_variable"].max()) * 1.9 + 10
    ordered = assets.assign(fin=assets["puissance"].cumsum())
    ordered["debut"] = ordered["fin"] - ordered["puissance"]
    names = []
    for row in ordered.itertuples():
        c = _shade(color(row.filiere), -0.35)
        if row.cout_variable > top * 0.2:
            names.append(
                {
                    "x": row.debut + total * 0.015,
                    "y": row.cout_variable / 2,
                    "text": row.element,
                    "pos": "right",
                    "color": c,
                }
            )
        else:
            names.append(
                {
                    "x": row.debut + total * 0.015,
                    "y": row.cout_variable,
                    "text": row.element,
                    "pos": "right",
                    "valign": "bottom",
                    "color": c,
                    "offset": [0, -4],
                }
            )
    phases = [("parc", _steps(ordered, "debut", "fin", "cout_variable", "element", "MW", names),
               450)]  # fmt: skip
    if demand:
        phases.append(
            (
                "demande",
                [
                    [
                        segments([segment(demand, 0, demand, top, BUY, 2.5)]),
                        texts(
                            [
                                {
                                    "x": demand,
                                    "y": top * 0.99,
                                    "text": f"demande des\nclients : {fr(demand)}{NNBSP}MW",
                                    "pos": "bottom",
                                    "color": BUY,
                                    "bg": "#fff",
                                    "size": SIZE_AXIS,
                                }
                            ]
                        ),
                    ]
                ],
                0,
            )
        )
    if demand and answer:
        y = top * 0.6
        arrows = [
            segment(demand, y, demand * 0.25, y, BUY, 2, arrow="fin"),
            segment(demand, y, total, y, SELL, 2, arrow="fin"),
        ]
        notes = [
            {
                "x": demand * 0.6,
                "y": y,
                "text": "à acheter\nsi moins cher",
                "pos": "top",
                "color": BUY,
                "bold": False,
                "size": SIZE_AXIS,
            },
            {
                "x": (demand + total) / 2,
                "y": y,
                "text": "à vendre\nsi plus cher",
                "pos": "top",
                "color": SELL,
                "bold": False,
                "size": SIZE_AXIS,
            },
        ]
        phases.append(("reponse", [[segments(arrows), texts(notes)]], 0))
    series = [
        *stage(phases, play),
        texts(_x_ticks(ordered["fin"]) + _y_ticks(ordered["cout_variable"])),
    ]
    return _base(
        grid={"left": 74, "right": 16, "top": 12, "bottom": 66},
        xAxis=axis(
            name="Puissance (MW)",
            name_gap=40,
            min=0,
            max=round(total * 1.12),
            labels=False,
            split=False,
        ),
        yAxis=axis(
            name="Coût variable (€/MWh)",
            name_gap=50,
            min=0,
            max=round(top),
            labels=False,
            split=False,
        ),
        tooltip=tooltip(),
        series=series,
    )
