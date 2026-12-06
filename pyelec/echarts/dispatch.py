"""Graphiques ECharts du court terme : coûts variables, merit order, équilibre, bourse.

Mêmes calculs et mêmes figures que `pyelec.dispatch` et `pyelec.bourse`
(versions matplotlib du poly et des TP).
"""

import itertools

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
    merit_order,
    solve_equilibrium,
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
    axis,
    box,
    boxes,
    fr,
    line,
    marks,
    segment,
    segments,
    texts,
    tooltip,
)
from pyelec.palette import color, label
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


def _steps(ordered: pd.DataFrame, start: str, end: str, value: str, name: str, unit: str):
    """Paliers d'une courbe d'offre : aires, traits épais, verticales de raccord."""
    items, series = [], []
    for row in ordered.itertuples():
        f = row.filiere
        x0, x1, y = getattr(row, start), getattr(row, end), getattr(row, value)
        tip = (
            f"<b>{getattr(row, name)}</b><br>{fr(x1 - x0, 1 if x1 - x0 < 20 else 0)}{NNBSP}{unit}"
            f" à {fr(y)}{EUR_MWH}"
        )
        items.append(box(x0, x1, 0, y, color(f), 0.3, tip))
        series.append(line([[x0, y], [x1, y]], color(f), 4, z=4))
    rows = list(ordered.itertuples())
    joins = [
        segment(
            getattr(a, end), getattr(a, value), getattr(a, end), getattr(b, value), TEXT_LIGHT, 1.2
        )
        for a, b in itertools.pairwise(rows)
    ]
    return [boxes(items), *series, segments(joins, z=3)]


# ---------------------------------------------------------------------------
# Coût variable des centrales au gaz


def gas_cost_option(costs: pd.DataFrame) -> dict:
    """Coût variable des CCG et des TAC décomposé : gaz, CO₂, VOM (barres empilées).

    `costs` : `pyelec.dispatch.gas_plant_costs`. Comme `dispatch.gas_cost_breakdown`.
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
            {
                "type": "bar",
                "name": name,
                "stack": "cout",
                "barWidth": "52%",
                "itemStyle": {"color": c, "borderColor": "#fff", "borderWidth": 1.5},
                "data": data,
            }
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
    series.append(texts(totals))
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


def fuel_prices_option(gas: pd.Series, annual: pd.DataFrame, start: str = "2019") -> dict:
    """Prix mensuel du gaz (TTF) et prix annuel du CO₂ (moyenne, minimum, maximum).

    Comme `dispatch.fuel_prices`. Infobulle : valeur du mois ou de l'année.
    """
    gas = gas[gas.index >= start]
    c = color("gaz")
    peak = gas.idxmax()
    co2 = annual.dropna(subset=["co2_eur_t"])
    years = [str(int(y)) for y in co2.index]
    span = co2.dropna(subset=["co2_min", "co2_max"])
    bars = [round(float(v), 1) for v in co2["co2_eur_t"]]
    whiskers = [
        segment(str(int(y)), r.co2_min, str(int(y)), r.co2_max, TEXT, 1.5)
        for y, r in span.iterrows()
    ]
    caps = [[str(int(y)), v] for y, v in span["co2_min"].items()]
    caps += [[str(int(y)), v] for y, v in co2["co2_max"].items()]
    return _base(
        title=[
            _title("Gaz au TTF (€/MWh PCS, moyenne mensuelle)", 50, 0, 20),
            _title("Quota de CO₂ (€/t, moyenne annuelle et extrêmes)", "64%", 0, 20),
        ],
        grid=[
            {"left": 50, "right": "40%", "top": 44, "bottom": 30},
            {"left": "66%", "right": 10, "top": 44, "bottom": 30},
        ],
        xAxis=[
            axis("time", 0, split=False, axisLabel={"formatter": "{yyyy}", "hideOverlap": True}),
            axis("category", 1, data=years, split=False),
        ],
        yAxis=[
            axis(grid=0, max=round(float(gas.max()) * 1.1), axisLine={"show": False}),
            axis(grid=1, max=round(float(co2["co2_max"].max()) * 1.12), axisLine={"show": False}),
        ],
        tooltip=tooltip("axis"),
        series=[
            line(
                [[d.strftime("%Y-%m-%d"), round(float(v), 1)] for d, v in gas.items()],
                c,
                2.5,
                name="Gaz au TTF",
                area_to=0,
                area_opacity=0.15,
                tooltip="fn:eur-mwh",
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
            {
                "type": "bar",
                "name": "Quota de CO₂",
                "tooltip": {"valueFormatter": "fn:eur-t"},
                "xAxisIndex": 1,
                "yAxisIndex": 1,
                "barWidth": "60%",
                "itemStyle": {"color": CO2, "opacity": 0.85},
                "label": {
                    "show": True,
                    "position": "inside",
                    "formatter": "fn:entier",
                    "color": "#fff",
                    "fontWeight": "bold",
                    "fontSize": SIZE_AXIS,
                },
                "data": bars,
            },
            segments(whiskers, grid=1),
            marks(caps, TEXT, [14, 2], grid=1, symbol="rect"),
        ],
    )


# ---------------------------------------------------------------------------
# Merit order et équilibre


def supply_curve_option(fleet: pd.DataFrame) -> dict:
    """Merit order : filières classées par coût variable croissant, en paliers.

    Comme `dispatch.supply_curve`. Infobulle : capacité et coût variable du palier.
    """
    ordered = merit_order(fleet).assign(nom=lambda d: d["filiere"].map(label))
    cap = float(ordered["fin"].iloc[-1])
    top = float(ordered["cout_variable"].max()) * 1.3
    labels = []
    for row in ordered.itertuples():
        narrow = row.capacite < 0.2 * cap
        x, pos, align = (
            (row.fin, "top", "right") if narrow else ((row.debut + row.fin) / 2, "top", "center")
        )
        if row.debut == 0:
            x, align = cap * 0.005, "left"
        labels.append(
            {
                "x": x,
                "y": row.cout_variable,
                "text": row.nom,
                "pos": pos,
                "align": align,
                "color": _shade(color(row.filiere), -0.3),
            }
        )
    ticks = _x_ticks(ordered["fin"]) + _y_ticks(ordered["cout_variable"])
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
            *_steps(ordered, "debut", "fin", "cout_variable", "nom", "GW"),
            segments([segment(cap, 0, cap, top, TEXT, 1.5, [4, 3])]),
            texts(
                labels
                + ticks
                + [
                    {
                        "x": cap,
                        "y": top,
                        "text": "capacité\ndu parc",
                        "pos": "right",
                        "valign": "top",
                        "bold": False,
                        "size": SIZE_AXIS,
                    }
                ]
            ),
        ],
    )


def equilibrium_option(
    fleet: pd.DataFrame, demand: pd.Series, surplus: bool = False, voll_label: str = "VOLL"
) -> dict:
    """Offre en paliers, demande à la VOLL (axe des prix interrompu), prix d'équilibre,
    surplus éventuels et énergie non distribuée.

    Comme `dispatch.equilibrium`. L'équilibre se calcule par `dispatch.solve_equilibrium`.
    """
    m = demand_model(fleet, demand)
    eq = solve_equilibrium(fleet, demand)
    ordered = m.ordered.assign(nom=lambda d: d["filiere"].map(label))
    xmax = max(m.cap, m.q_rigid + m.width) * 1.06
    ymax = m.voll * 1.12
    gap = m.cmax * 0.08
    series = []
    if surplus:
        q = [0.0, min(m.q_rigid, eq.quantity), eq.quantity]
        series.append(
            line(
                [[x, round(float(m.price(x)), 2)] for x in q],
                CONSUMER,
                0,
                area_to=eq.price,
                area_color=CONSUMER,
                z=0,
            )
        )
        prod = [
            box(r.debut, min(r.fin, eq.quantity), r.cout_variable, eq.price, PRODUCER)
            for r in ordered.itertuples()
            if min(r.fin, eq.quantity) > r.debut and r.cout_variable < eq.price
        ]
        series.append(boxes(prod, z=0))
    series += _steps(ordered, "debut", "fin", "cout_variable", "nom", "GW")
    if not surplus:
        labels = []
        for row in ordered.itertuples():
            narrow = row.capacite < 0.2 * m.cap
            x, align = (row.fin, "right") if narrow else ((row.debut + row.fin) / 2, "center")
            if row.debut == 0:
                x, align = xmax * 0.005, "left"
            labels.append(
                {
                    "x": x,
                    "y": row.cout_variable,
                    "text": row.nom,
                    "pos": "top",
                    "align": align,
                    "color": _shade(color(row.filiere), -0.3),
                }
            )
        series.append(texts(labels))

    demand_line = [[0, m.voll], [m.q_rigid, m.voll], [m.q_rigid + m.width, 0]]
    series.append(line(demand_line, DEMAND, 3, z=5))
    # Axe interrompu entre l'échelle réelle et la VOLL
    series.append(boxes([box(-xmax * 0.002, xmax, m.y_break, m.y_break + gap, "#fff")], z=6))
    breaks = [
        segment(-xmax * 0.012, y - gap * 0.3, xmax * 0.012, y + gap * 0.3, TEXT, 1.3)
        for y in (m.y_break, m.y_break + gap)
    ]
    ticks = [c for c in ordered["cout_variable"] if c > 0]
    notes = _y_ticks(
        [*ticks, m.voll],
        [*(fr(c) for c in ticks), voll_label],
        [TEXT_LIGHT] * len(ticks) + [DEMAND],
    )
    notes.append(
        {
            "x": m.q_rigid * 0.04,
            "y": m.voll + m.cmax * 0.05,
            "text": "demande",
            "pos": "right",
            "valign": "bottom",
            "color": DEMAND,
            "size": 21,
        }
    )
    # Point d'équilibre et prix
    marks_ = [
        segment(eq.quantity, 0, eq.quantity, eq.price, TEXT_LIGHT, 1.3, "dotted"),
        segment(0, eq.price, eq.quantity, eq.price, TEXT, 1.3, [5, 4]),
        *breaks,
    ]
    notes.append({"x": eq.quantity, "y": 0, "text": "q*", "pos": "bottom", "size": 21})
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
    if surplus:
        notes.append(
            {
                "x": eq.quantity * 0.35,
                "y": (eq.price + m.y_break) / 2,
                "text": "surplus des\nconsommateurs",
                "color": _shade(DEMAND, -0.35),
                "bg": CONSUMER,
            }
        )
        notes.append(
            {
                "x": eq.quantity * 0.6,
                "y": eq.price * 0.55,
                "text": "surplus des\nproducteurs",
                "color": _shade(ACCENTS["production"], -0.45),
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
    series += [
        segments(marks_, z=7),
        marks([[eq.quantity, eq.price]], TEXT, 12, tips=[price_tip]),
        texts(notes, z=11),
    ]
    return _base(
        grid={"left": 70, "right": 20, "top": 16, "bottom": 36},
        xAxis=axis(min=0, max=round(xmax, 1), labels=False, split=False),
        yAxis=axis(name="€/MWh", name_gap=52, min=0, max=round(ymax, 1), labels=False, split=False),
        tooltip=tooltip(),
        series=series,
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
    assets: pd.DataFrame, demand: float | None = None, answer: bool = False
) -> dict:
    """Coût variable du portefeuille en paliers, et la demande des clients s'il y en a.

    Comme `bourse.portfolio_offer`. Avec `answer`, les flèches de la réponse.
    """
    total = float(assets["puissance"].sum())
    top = float(assets["cout_variable"].max()) * 1.9 + 10
    ordered = assets.assign(fin=assets["puissance"].cumsum())
    ordered["debut"] = ordered["fin"] - ordered["puissance"]
    series = _steps(ordered, "debut", "fin", "cout_variable", "element", "MW")
    notes = []
    for row in ordered.itertuples():
        c = _shade(color(row.filiere), -0.35)
        if row.cout_variable > top * 0.2:
            notes.append(
                {
                    "x": row.debut + total * 0.015,
                    "y": row.cout_variable / 2,
                    "text": row.element,
                    "pos": "right",
                    "color": c,
                }
            )
        else:
            notes.append(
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
    notes += _x_ticks(ordered["fin"]) + _y_ticks(ordered["cout_variable"])
    lines = []
    if demand:
        lines.append(segment(demand, 0, demand, top, BUY, 2.5))
        notes.append(
            {
                "x": demand,
                "y": top * 0.99,
                "text": f"demande des\nclients : {fr(demand)}{NNBSP}MW",
                "pos": "bottom",
                "color": BUY,
                "bg": "#fff",
                "size": SIZE_AXIS,
            }
        )
    if demand and answer:
        y = top * 0.6
        lines.append(segment(demand, y, demand * 0.25, y, BUY, 2, arrow="fin"))
        lines.append(segment(demand, y, total, y, SELL, 2, arrow="fin"))
        notes.append(
            {
                "x": demand * 0.6,
                "y": y,
                "text": "à acheter\nsi moins cher",
                "pos": "top",
                "color": BUY,
                "bold": False,
                "size": SIZE_AXIS,
            }
        )
        notes.append(
            {
                "x": (demand + total) / 2,
                "y": y,
                "text": "à vendre\nsi plus cher",
                "pos": "top",
                "color": SELL,
                "bold": False,
                "size": SIZE_AXIS,
            }
        )
    series += [segments(lines), texts(notes)]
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
