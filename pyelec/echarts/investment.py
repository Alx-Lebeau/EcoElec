"""Graphiques ECharts du long terme : LCOE, annuités, *screening curves*, monotones, rentes.

Mêmes calculs et mêmes figures que `pyelec.investment` (versions matplotlib du poly
et des TP).
"""

import numpy as np
import pandas as pd

from pyelec.echarts.core import (
    NNBSP,
    SIZE_AXIS,
    TEXT,
    TEXT_LIGHT,
    _base,
    _title,
    axis,
    box,
    boxes,
    fr,
    hours_axis,
    legend,
    line,
    marks,
    segment,
    segments,
    stage,
    texts,
    tooltip,
)
from pyelec.investment import (
    DEMAND,
    ENVELOPE,
    HOURS,
    INTEREST,
    CaptureExample,
    envelope,
    level,
    optimal_fleet,
    total_cost,
)
from pyelec.palette import color, label
from pyelec.schema import _shade

EUR_MWH = f"{NNBSP}€/MWh"
HOURS_GRID = np.arange(0, HOURS + 1, 120.0)  # abscisses des droites (infobulle d'axe)


def _dark(f: str, factor: float = -0.3) -> str:
    return _shade(color(f), factor)


def _curve(values: np.ndarray, step: int = 6) -> list[list[float]]:
    """Courbe horaire classée (monotone), un point toutes les `step` heures (poids)."""
    x = np.arange(len(values)) + 0.5
    keep = np.unique(np.r_[np.arange(0, len(values), step), len(values) - 1])
    return [[round(float(x[i]), 1), round(float(values[i]), 2)] for i in keep]


def _sorted_steps(prices: pd.Series, cap: float):
    """Monotone des prix en paliers : (filière marginale, début, fin, prix, prix affiché)."""
    order = np.argsort(-prices.to_numpy(), kind="stable")
    p = prices.to_numpy()[order]
    marginal = prices.attrs["marginale"].to_numpy()[order]
    hours = np.arange(len(p)) + 0.5
    steps = []
    for f in dict.fromkeys(marginal):
        m = marginal == f
        x0, x1 = hours[m][0] - 0.5, hours[m][-1] + 0.5
        steps.append((f, float(x0), float(x1), float(p[m][0]), float(min(p[m][0], cap))))
    return steps


# ---------------------------------------------------------------------------
# LCOE et annuité


def lcoe_curves_option(options: pd.DataFrame, hours_min: float = 500) -> dict:
    """Coût moyen du MWh selon la durée de fonctionnement : le classement s'inverse.

    Comme `investment.lcoe_curves`. Infobulle : coût de chaque filière à la durée survolée.
    """
    h = np.unique(np.r_[np.arange(hours_min, HOURS, 100.0), HOURS])
    series = []
    last = []
    for f, r in options.iterrows():
        values = r.cout_fixe / h + r.cout_variable
        last.append(values[-1])
        series.append(
            line(
                [[float(x), round(float(v), 1)] for x, v in zip(h, values, strict=True)],
                color(f),
                3,
                name=label(f),
                tooltip="fn:eur-mwh",
                end_label=label(f),
            )
        )
    return _base(
        grid={"left": 66, "right": 110, "top": 14, "bottom": 56},
        xAxis=hours_axis(name="Heures de fonctionnement par an", name_gap=34),
        yAxis=axis(
            name="Coût moyen (€/MWh)",
            name_gap=48,
            min=0,
            max=round(max(last) * 2.6, -1),
            axisLine={"show": False},
        ),
        tooltip=tooltip("axis"),
        series=series,
    )


def lcoe_discount_option(values: pd.DataFrame, hours: dict[str, float]) -> dict:
    """Coût moyen du MWh selon le taux d'actualisation, à durée de fonctionnement donnée.

    `values` : `investment.lcoe_by_rate(hours)`. Comme `investment.lcoe_discount`.
    """
    rates = values.index.to_numpy() * 100
    series = [
        line(
            [
                [round(float(x), 2), round(float(v), 1)]
                for x, v in zip(rates, values[f], strict=True)
            ],
            color(f),
            3,
            name=label(f),
            tooltip="fn:eur-mwh",
            end_label=f"{label(f)}\n({fr(h)} h)",
        )
        for f, h in hours.items()
    ]
    return _base(
        grid={"left": 66, "right": 110, "top": 14, "bottom": 56},
        xAxis=axis(
            name="Taux d'actualisation (%)",
            name_gap=34,
            min=0,
            max=round(rates[-1]),
            split=False,
            formatter="fn:milliers",
        ),
        yAxis=axis(
            name="Coût moyen (€/MWh)",
            name_gap=48,
            min=0,
            max=round(float(values.to_numpy().max()) * 1.1, -1),
            axisLine={"show": False},
        ),
        tooltip=tooltip("axis", axisPointer={"label": {"formatter": "fn:taux"}}),
        series=series,
    )


def capture_price_option(example: CaptureExample) -> dict:
    """Semaine type : production éolienne en barres, prix en paliers, prix moyen, prix
    capté et LCOE en lignes horizontales. Comme `investment.capture_price`."""
    tab = example.table
    c = color("eolien")
    days = [j.capitalize() for j in tab["jour"]]
    wind = "Production éolienne"
    lines = [
        (example.mean_price, "Prix moyen", TEXT_LIGHT, [2, 3]),
        (example.lcoe, "LCOE", TEXT, [7, 4]),
        (example.captured_price, "Prix capté", _shade(c, -0.35), "solid"),
    ]
    series = [
        {
            "type": "bar",
            "name": wind,
            "yAxisIndex": 1,
            "barWidth": "80%",
            "itemStyle": {"color": _shade(c, 0.55)},
            "tooltip": {"valueFormatter": "fn:pourcent"},
            "data": [round(float(v) * 100, 1) for v in tab["facteur_charge_eolien"]],
        },
        {
            "type": "line",
            "name": "Prix du jour",
            "step": "middle",
            "symbol": "none",
            "lineStyle": {"color": TEXT, "width": 2.5},
            "itemStyle": {"color": TEXT},
            "z": 4,
            "tooltip": {"valueFormatter": "fn:eur-mwh"},
            "data": [round(float(v), 1) for v in tab["prix"]],
        },
    ]
    names = ["Prix du jour"]
    for value, name, col, dash in lines:
        full = f"{name} : {fr(value)}{EUR_MWH}"
        names.append(full)
        series.append(
            {
                "type": "line",
                "name": full,
                "data": [],
                "symbol": "none",
                "lineStyle": {"color": col, "width": 2.4, "type": dash},
                "itemStyle": {"color": col},
                "z": 5,
                "markLine": {
                    "silent": True,
                    "symbol": "none",
                    "animation": False,
                    "label": {"show": False},
                    "lineStyle": {"color": col, "width": 2.4, "type": dash},
                    "data": [{"yAxis": round(float(value), 2)}],
                },
            }
        )
    names.append(wind)
    return _base(
        legend=legend(names, itemGap=14, textStyle={"fontSize": 16, "color": TEXT}),
        grid={"left": 66, "right": 66, "top": 44, "bottom": 30},
        xAxis=axis("category", data=days, split=False, axisLabel={"color": TEXT}),
        yAxis=[
            axis(
                name="Prix (€/MWh)",
                name_gap=46,
                min=0,
                max=round(float(tab["prix"].max()) * 1.2, -1),
                axisLine={"show": False},
            ),
            axis(
                name="Éolien (% de la puissance)",
                name_gap=44,
                min=0,
                max=100,
                split=False,
                axisLine={"lineStyle": {"color": _shade(c, -0.1)}},
                axisLabel={"color": _shade(c, -0.3)},
                nameTextStyle={"color": _shade(c, -0.3)},
            ),
        ],
        tooltip=tooltip("axis"),
        series=series,
    )


def annuity_option(options: pd.DataFrame, filiere: str) -> dict:
    """Annuités constantes d'un MW sur sa durée de vie : remboursement et intérêts.

    Comme `investment.annuity_schedule`.
    """
    row = options.loc[filiere]
    r, n, a = row.taux_actualisation, int(row.duree_vie), row.annuite / 1000
    remaining, interest, principal = row.investissement, [], []
    for _ in range(n):
        i = remaining * r
        interest.append(i)
        principal.append(a - i)
        remaining -= a - i
    names = ["remboursement du capital", "rémunération du capital"]
    bar = {
        "type": "bar",
        "stack": "annuite",
        "barWidth": "80%",
        "tooltip": {"valueFormatter": "fn:keur-mw-1"},
    }
    return _base(
        legend=legend(names, left=70),
        grid={"left": 66, "right": 128, "top": 44, "bottom": 52},
        xAxis=axis(
            "category",
            name="Année",
            name_gap=30,
            data=[str(y) for y in range(1, n + 1)],
            split=False,
            axisLabel={"interval": 9},
        ),
        yAxis=axis(
            name="k€/MW/an", name_gap=48, min=0, max=round(a * 1.45, -1), axisLine={"show": False}
        ),
        tooltip=tooltip("axis"),
        series=[
            {
                **bar,
                "name": names[0],
                "itemStyle": {"color": color(filiere)},
                "data": [round(v, 2) for v in principal],
            },
            {
                **bar,
                "name": names[1],
                "itemStyle": {"color": INTEREST},
                "data": [round(v, 2) for v in interest],
                "markLine": {
                    "silent": True,
                    "symbol": "none",
                    "animation": False,
                    "lineStyle": {"color": TEXT, "width": 1.5, "type": [5, 4]},
                    "label": {
                        "position": "end",
                        "formatter": f"annuité\n{fr(a)} k€/MW/an",
                        "color": TEXT,
                        "fontSize": SIZE_AXIS,
                        "fontWeight": "bold",
                        "lineHeight": 21,
                    },
                    "data": [{"yAxis": round(a, 2)}],
                },
            },
        ],
    )


# ---------------------------------------------------------------------------
# Screening curves


def _screening_phases(
    options: pd.DataFrame, lower: bool, breakeven: bool, grid: int, ymax: float
) -> list:
    """Droites de coût total (k€/MW/an), enveloppe inférieure et durées d'équilibre.

    Phases pour `core.stage` : « droites » (une filière après l'autre), « enveloppe »
    (de la pointe à la base), « equilibres » (durées où l'on change de filière).
    """
    costs = total_cost(options, HOURS_GRID) / 1000
    segs = envelope(options)
    droites, contour, equilibres = [], [], []
    for f in options.index:
        c = color(f)
        data = [[float(x), round(float(v), 1)] for x, v in costs[f].items()]
        if lower:
            curve = line(
                data,
                c,
                1.6,
                name=label(f),
                grid=grid,
                dash=[6, 4],
                opacity=0.5,
                tooltip="fn:keur-mw",
            )
        else:
            curve = line(data, c, 3, name=label(f), grid=grid, tooltip="fn:keur-mw")
        r = options.loc[f]
        end = costs[f].iloc[-1]
        if end <= ymax * 0.95:
            note = {"x": HOURS, "y": end, "text": label(f), "pos": "right", "color": _dark(f)}
        else:  # étiquette là où la droite sort du cadre
            y = ymax * 0.95
            x = (y * 1000 - r.cout_fixe) / r.cout_variable + 150
            note = {
                "x": x,
                "y": y,
                "text": label(f),
                "pos": "right",
                "valign": "top",
                "color": _dark(f),
            }
        droites.append([curve, texts([note], grid=grid)])
    if lower:
        x = np.unique(np.concatenate([[0, HOURS], [s.start for s in segs]]))
        y = total_cost(options, x).min(axis=1).to_numpy() / 1000
        area = line(
            [[float(a), round(float(b), 1)] for a, b in zip(x, y, strict=True)],
            ENVELOPE,
            0,
            grid=grid,
            area_to=0,
            area_color=ENVELOPE,
            z=0,
        )
        contour.append([area])
        for s in segs:
            r = options.loc[s.filiere]
            xs = [s.start, s.end]
            group = [
                line(
                    [[x_, round((r.cout_fixe + r.cout_variable * x_) / 1000, 1)] for x_ in xs],
                    color(s.filiere),
                    6,
                    grid=grid,
                    z=4,
                    lineStyle={"cap": "round"},
                )
            ]
            if s.end - s.start > 1200:
                group.append(
                    texts(
                        [
                            {
                                "x": (s.start + s.end) / 2,
                                "y": ymax * 0.04,
                                "text": label(s.filiere),
                                "pos": "top",
                                "color": _dark(s.filiere, -0.35),
                            }
                        ],
                        grid=grid,
                    )
                )
            contour.append(group)
    if breakeven:
        lines, points, notes = [], [], []
        for s in segs[1:]:
            r = options.loc[s.filiere]
            y = (r.cout_fixe + r.cout_variable * s.start) / 1000
            lines.append(segment(s.start, 0, s.start, y, TEXT, 1.3, "dotted"))
            points.append([s.start, y])
            if s.start >= 150:
                notes.append({"x": s.start, "y": ymax, "text": f"{fr(s.start)} h", "pos": "top"})
        equilibres.append(
            [
                marks(points, TEXT, 11, hollow=True, grid=grid),
                segments(lines, grid=grid),
                texts(notes, grid=grid),
            ]
        )
    return [("droites", droites, 350), ("enveloppe", contour, 450), ("equilibres", equilibres, 0)]


def _screening_ymax(options: pd.DataFrame) -> float:
    base = options.loc[envelope(options)[-1].filiere]
    return (base.cout_fixe + base.cout_variable * HOURS) / 1000 * 1.7


def screening_curves_option(
    options: pd.DataFrame,
    lower: bool = False,
    breakeven: bool = False,
    zoom: bool = False,
    play=True,
) -> dict:
    """Coût total annuel d'un MW selon sa durée de fonctionnement (k€/MW/an).

    Comme `investment.screening_curves`. `zoom` ajoute en dessous les premières heures
    (`investment.shedding_zoom`), où la droite du délestage devient lisible. `play` :
    phases animées (`core.stage`) parmi « droites », « enveloppe », « equilibres »,
    « zoom ».
    """
    ymax = _screening_ymax(options)
    y_axis = {
        "name": "Coût total (k€/MW/an)",
        "name_gap": 52,
        "min": 0,
        "axisLine": {"show": False},
    }
    if not zoom:
        return _base(
            grid={"left": 70, "right": 104, "top": 30, "bottom": 56},
            xAxis=hours_axis(name="Heures de fonctionnement par an", name_gap=34),
            yAxis=axis(max=round(ymax), **y_axis),
            tooltip=tooltip("axis"),
            series=stage(_screening_phases(options, lower, breakeven, 0, ymax), play),
        )
    segs = envelope(options)
    cut = next(s.end for s in segs if s.filiere == "delestage")
    hmax = cut * 3
    nxt = options.loc[segs[1].filiere]
    zmax = (nxt.cout_fixe + nxt.cout_variable * hmax) / 1000 * 2.2
    h = np.linspace(0, hmax, 31)
    costs = total_cost(options, h) / 1000
    phases = _screening_phases(options, lower, breakeven, 0, ymax)
    series, notes = [], []
    for f in options.index:
        data = [[round(float(x), 3), round(float(v), 2)] for x, v in costs[f].items()]
        series.append(line(data, color(f), 3, name=label(f), grid=1))
        if costs[f].iloc[-1] < zmax:
            notes.append(
                {
                    "x": hmax,
                    "y": costs[f].iloc[-1],
                    "text": label(f),
                    "pos": "right",
                    "color": _dark(f),
                }
            )
    r = options.loc["delestage"]
    y_label = zmax * 0.6
    notes.append(
        {
            "x": y_label * 1000 / r.cout_variable + hmax * 0.04,
            "y": y_label,
            "text": label("delestage"),
            "pos": "right",
            "color": _dark("delestage"),
        }
    )
    y = r.cout_variable * cut / 1000
    notes += [
        {
            "x": v,
            "y": 0,
            "text": t,
            "pos": "bottom",
            "color": TEXT_LIGHT,
            "size": SIZE_AXIS,
            "bold": False,
        }
        for v, t in ((0, "0"), (cut, f"{fr(cut)} h"), (hmax, f"{fr(hmax)} h"))
    ]
    series += [
        segments([segment(cut, 0, cut, y, TEXT, 1.3, "dotted")], grid=1),
        marks([[cut, y]], TEXT, 11, hollow=True, grid=1),
        texts(notes, grid=1),
    ]
    series = stage([*phases, ("zoom", [series], 0)], play)
    return _base(
        title=_title("Zoom sur les premières heures", 70, "71%", 19),
        grid=[
            {"left": 70, "right": 104, "top": 30, "height": "52%"},
            {"left": 70, "right": 104, "top": "79%", "bottom": 30},
        ],
        xAxis=[
            hours_axis(0),
            axis(grid=1, min=0, max=round(hmax, 2), labels=False, split=False),
        ],
        yAxis=[
            axis(grid=0, max=round(ymax), **y_axis),
            axis(
                grid=1,
                name="k€/MW/an",
                name_gap=52,
                min=0,
                max=round(zmax),
                axisLine={"show": False},
                splitNumber=2,
            ),
        ],
        tooltip=tooltip("axis"),
        series=series,
    )


# ---------------------------------------------------------------------------
# Courbe de charge et monotone


def chronological_load_option(load: pd.Series) -> dict:
    """Courbe de charge horaire d'une année, dans l'ordre chronologique.

    Comme `investment.chronological_load`, avec zoom à la molette.
    """
    data = [[t.strftime("%Y-%m-%d %H:%M"), round(float(v), 1)] for t, v in load.items()]
    return _base(
        animation=False,  # 8 760 points
        grid={"left": 56, "right": 16, "top": 14, "bottom": 56},
        xAxis=axis(
            "time",
            name="Heures de l'année, dans l'ordre",
            name_gap=34,
            split=False,
            splitNumber=12,
            axisLabel={"formatter": "fn:mois-initiale"},
        ),
        yAxis=axis(
            name="GW",
            name_gap=40,
            min=0,
            max=round(float(load.max()) * 1.1),
            axisLine={"show": False},
        ),
        dataZoom=[{"type": "inside", "filterMode": "none"}],
        tooltip=tooltip("axis"),
        series=[
            line(
                data,
                DEMAND,
                0.8,
                name="Consommation",
                area_to=0,
                area_color=_shade(DEMAND, 0.8),
                tooltip="fn:gw-1",
                sampling="lttb",
            )
        ],
    )


def load_duration_option(ldc: np.ndarray, marks_: tuple[float, ...] = ()) -> dict:
    """Monotone de charge. `marks_` : durées (h) dont on lit la puissance dépassée.

    Comme `investment.load_duration`.
    """
    lines, points, notes = [], [], []
    for h in marks_:
        p = level(ldc, h)
        lines += [
            segment(h, 0, h, p, TEXT, 1.3, "dotted"),
            segment(0, p, h, p, TEXT, 1.3, "dotted"),
        ]
        points.append([h, p])
        notes.append(
            {
                "x": h,
                "y": p,
                "text": f"{fr(p)} GW dépassés\npendant {fr(h)} h",
                "pos": "right",
                "valign": "bottom",
                "offset": [8, -8],
                "bold": False,
            }
        )
    return _base(
        grid={"left": 56, "right": 16, "top": 14, "bottom": 56},
        xAxis=hours_axis(
            name="Heures de l'année, classées par consommation décroissante", name_gap=34
        ),
        yAxis=axis(
            name="GW", name_gap=40, min=0, max=round(float(ldc[0]) * 1.1), axisLine={"show": False}
        ),
        tooltip=tooltip("axis", axisPointer={"label": {"formatter": "fn:heures"}}),
        series=[
            line(
                _curve(ldc),
                DEMAND,
                3,
                name="Consommation",
                area_to=0,
                area_color=_shade(DEMAND, 0.8),
                tooltip="fn:gw-1",
            ),
            segments(lines),
            marks(points, TEXT, 10),
            texts(notes),
        ],
    )


def screening_method_option(options: pd.DataFrame, ldc: np.ndarray, play=True) -> dict:
    """*Screening curves* au-dessus de la monotone : durées d'équilibre → capacités.

    Comme `investment.screening_method`. Infobulle : capacité de chaque tranche.
    Les tranches se projettent l'une après l'autre, de la base à la pointe. `play` :
    phases animées (`core.stage`), celles des *screening curves*, « monotone » et
    « tranches ».
    """
    fleet = optimal_fleet(options, ldc)
    ymax = _screening_ymax(options)
    phases = _screening_phases(options, lower=True, breakeven=True, grid=0, ymax=ymax)
    gap, label_y = ldc[0] * 0.24, np.inf  # étiquettes sur deux lignes
    tranches = []
    for f, r in fleet.iterrows():
        c = color(f)
        band = np.clip(ldc, r.bas, r.haut)
        group = [
            line(
                _curve(band),
                _shade(c, 0.35),
                0,
                grid=1,
                area_to=float(r.bas),
                area_color=_shade(c, 0.35),
                z=1,
            )
        ]
        small = r.capacite < 0.05 * ldc[0]
        text = f"{label(f)}\n{fr(r.capacite, 1 if small else 0)} GW"
        label_y = min((r.bas + r.haut) / 2, label_y - gap)
        group.append(
            texts(
                [{"x": HOURS, "y": label_y, "text": text, "pos": "right", "color": _dark(f)}],
                grid=1,
            )
        )
        if r.debut > 0:
            lines = []
            if r.debut >= 150:
                lines.append(
                    segment(r.debut, 0, r.debut, float(ldc[0]) * 1.08, TEXT, 1.3, "dotted")
                )
                group.append(
                    segments([segment(r.debut, 0, r.debut, ymax, TEXT, 1.3, "dotted")], grid=0, z=3)
                )
            lines.append(segment(r.debut, r.haut, HOURS, r.haut, TEXT, 1.3, "dotted"))
            group += [segments(lines, grid=1), marks([[r.debut, r.haut]], TEXT, 9, grid=1)]
        tranches.append(group)
    monotone = line(_curve(ldc), DEMAND, 2.5, name="Consommation", grid=1, z=5, tooltip="fn:gw-1")
    series = stage([*phases, ("monotone", [[monotone]], 0), ("tranches", tranches, 800)], play)
    return _base(
        grid=[
            {"left": 66, "right": 112, "top": 30, "height": "38%"},
            {"left": 66, "right": 112, "top": "50%", "bottom": 56},
        ],
        xAxis=[
            hours_axis(0, labels=False),
            hours_axis(
                1, name="Heures de l'année, classées par consommation décroissante", name_gap=34
            ),
        ],
        yAxis=[
            axis(
                grid=0,
                name="k€/MW/an",
                name_gap=48,
                min=0,
                max=round(ymax),
                axisLine={"show": False},
                splitNumber=3,
            ),
            axis(
                grid=1,
                name="Consommation (GW)",
                name_gap=48,
                min=0,
                max=round(float(ldc[0]) * 1.08),
                axisLine={"show": False},
            ),
        ],
        axisPointer={"link": [{"xAxisIndex": "all"}]},
        tooltip=tooltip("axis"),
        series=series,
    )


# ---------------------------------------------------------------------------
# Couverture des coûts du parc optimal


def price_duration_option(prices: pd.Series, options: pd.DataFrame, cap: float = 200.0) -> dict:
    """Monotone des prix horaires, en paliers colorés par filière marginale.

    Comme `investment.price_duration` : les heures à la VOLL, hors d'échelle, sont
    signalées par une flèche. Infobulle : filière marginale, durée, prix.
    """
    items, series, notes, arrows = [], [], [], []
    for f, x0, x1, p, y in _sorted_steps(prices, cap):
        c = color(f)
        tip = f"<b>{label(f)}</b> marginal<br>{fr(x1 - x0)} h à {fr(p)}{EUR_MWH}"
        items.append(box(x0, x1, 0, y, _shade(c, 0.6), 1, tip))
        series.append(line([[x0, y], [x1, y]], c, 4, z=4))
        if f == "delestage":
            arrows.append(segment(1500, cap * 0.93, x1, cap * 0.99, TEXT, 1.3, arrow="fin"))
            notes.append(
                {
                    "x": 1500,
                    "y": cap * 0.93,
                    "text": f"VOLL : {fr(p)}{EUR_MWH} pendant {fr(x1 - x0)} h",
                    "pos": "right",
                }
            )
        elif x1 - x0 > 600:
            notes.append(
                {
                    "x": (x0 + x1) / 2,
                    "y": y,
                    "text": label(f),
                    "pos": "top",
                    "color": _dark(f, -0.35),
                }
            )
    return _base(
        grid={"left": 66, "right": 20, "top": 14, "bottom": 56},
        xAxis=hours_axis(name="Heures de l'année, classées par prix décroissant", name_gap=34),
        yAxis=axis(
            name="Prix (€/MWh)", name_gap=46, min=0, max=round(cap * 1.02), axisLine={"show": False}
        ),
        tooltip=tooltip(),
        series=[boxes(items), *series, segments(arrows), texts(notes)],
    )


def rent_option(
    prices: pd.Series,
    options: pd.DataFrame,
    rents: pd.DataFrame,
    filiere: str,
    cap: float = 200.0,
    play=True,
) -> dict:
    """Rente d'un MW de `filiere` : aire entre la monotone des prix et son coût variable,
    puis la même rente en barre, découpée par filière marginale, face au coût fixe.

    Comme `investment.rent_of`. Mêmes couleurs dans les deux panneaux. Le graphique se
    construit dans l'ordre du calcul : le coût variable, la rente heure par heure (de la
    pointe à la base), la rente totale, puis le coût fixe qu'elle couvre. `play` : phases
    animées (`core.stage`) parmi « prix », « cout », « rente », « barres ».
    """
    cv = float(options.loc[filiere, "cout_variable"])
    price_boxes, price_lines, rente = [], [], []
    for f, x0, x1, p, y in _sorted_steps(prices, cap):
        price_boxes.append(box(x0, x1, 0, y, ENVELOPE))
        price_lines.append(line([[x0, y], [x1, y]], color(f), 3, z=4))
        if p > cv and f != "delestage":
            k = rents.loc[filiere, f] / 1000
            tip = f"<b>{label(f)}</b> marginal<br>rente : {fr(k, 1)} k€/MW/an"
            number = {"x": (x0 + x1) / 2, "y": (cv + y) / 2, "text": fr(k, 1), "color": "#fff"}
            rente.append(
                [
                    boxes([box(x0, x1, cv, y, color(f), 0.55, tip)], z=2, enter="fondu"),
                    texts([number]),
                ]
            )
    shed = [s for s in _sorted_steps(prices, cap) if s[0] == "delestage"]
    if shed and shed[0][3] > cv:
        _, x0, x1, p, _ = shed[0]
        note = {
            "x": 1400,
            "y": cap * 0.93,
            "pos": "right",
            "color": color("delestage"),
            "text": f"+ {fr(rents.loc[filiere, 'delestage'] / 1000, 1)} en {fr(x1 - x0)} h"
            f" à la VOLL ({fr(p)}{EUR_MWH})",
        }
        rente.append(
            [
                segments([segment(1400, cap * 0.93, x1, cap * 0.99, TEXT, 1.3, arrow="fin")]),
                texts([note]),
            ]
        )
    arrows = [segment(0, cv, HOURS, cv, color(filiere), 2, [6, 4])]
    notes = []
    notes.append(
        {
            "x": HOURS * 0.98,
            "y": cv,
            "text": f"coût variable {label(filiere)}",
            "pos": "top",
            "align": "right",
            "color": _dark(filiere),
        }
    )

    sources = [c for c in rents.columns if c not in ("rente", "cout_fixe")]
    bars, total = [], 0.0
    for s in sources:
        v = rents.loc[filiere, s] / 1000
        if v <= 0:
            continue
        name = "VOLL" if s == "delestage" else label(s)
        bars.append(
            {
                "type": "bar",
                "name": name,
                "stack": "rente",
                "xAxisIndex": 1,
                "yAxisIndex": 1,
                "barWidth": "62%",
                "itemStyle": {"color": color(s), "opacity": 1 if s == "delestage" else 0.55},
                "label": {
                    "show": True,
                    "position": "inside",
                    "formatter": f"{fr(v, 1)}\n{name}",
                    "color": "#fff",
                    "fontWeight": "bold",
                    "fontSize": 16,
                    "lineHeight": 19,
                },
                "data": [
                    {
                        "value": round(v, 2),
                        "tip": f"<b>Rente</b>, {name} marginal : {fr(v, 1)} k€/MW/an",
                    },
                    "-",
                ],
            }
        )
        total += v
    cf = rents.loc[filiere, "cout_fixe"] / 1000
    bars.append(
        {
            "type": "bar",
            "name": "coût fixe",
            "stack": "rente",
            "xAxisIndex": 1,
            "yAxisIndex": 1,
            "barWidth": "62%",
            "itemStyle": {
                "color": "#fff",
                "borderColor": TEXT,
                "borderWidth": 1.5,
                "decal": {
                    "symbol": "rect",
                    "symbolSize": 1,
                    "dashArrayX": [1, 0],
                    "dashArrayY": [2, 5],
                    "rotation": -0.785,
                    "color": TEXT_LIGHT,
                },
            },
            "data": [
                "-",
                {"value": round(cf, 2), "tip": f"<b>Coût fixe</b> : {fr(cf, 1)} k€/MW/an"},
            ],
        }
    )
    totals = [
        {"x": "rente", "y": total, "text": fr(total, 1), "pos": "top"},
        {"x": "coût\nfixe", "y": cf, "text": fr(cf, 1), "pos": "top"},
    ]
    return _base(
        title=[
            _title(f"Rente d'un MW de {label(filiere)} (k€/an)", 66, 0, 19),
            _title("k€/MW/an", "79%", 0, 19),
        ],
        grid=[
            {"left": 66, "right": "28%", "top": 34, "bottom": 52},
            {"left": "79%", "right": 6, "top": 34, "bottom": 52},
        ],
        xAxis=[
            hours_axis(0, name="Heures, classées par prix décroissant", name_gap=32),
            axis(
                "category",
                1,
                data=["rente", "coût\nfixe"],
                split=False,
                axisLabel={"color": TEXT, "fontSize": SIZE_AXIS, "lineHeight": 19},
            ),
        ],
        yAxis=[
            axis(
                grid=0,
                name="Prix (€/MWh)",
                name_gap=46,
                min=0,
                max=round(cap * 1.02),
                axisLine={"show": False},
            ),
            axis(grid=1, min=0, max=round(cf * 1.2), axisLine={"show": False}, splitNumber=3),
        ],
        tooltip=tooltip(),
        series=stage(
            [
                ("prix", [[boxes(price_boxes), *price_lines]], 0),
                ("cout", [[segments(arrows), texts(notes)]], 0),
                ("rente", rente, 350),
                (
                    "barres",
                    [
                        [*bars[:-1], texts(totals[:1], grid=1)],
                        [bars[-1], texts(totals[1:], grid=1)],
                    ],
                    900,
                ),
            ],
            play,
        ),
    )
