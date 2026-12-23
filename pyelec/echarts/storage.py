"""Formation des prix avec un stockage : version ECharts de `storage.dispatch_figure`.

Un graphique par étapes (`core.chart`) : la question, le dispatch, puis les cadres de la
réponse, révélés avec les fragments de la slide.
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
    legend,
    line,
    tooltip,
)
from pyelec.schema import _shade
from pyelec.storage import COLORS, HATCHED, HIGHLIGHT, LABELS, Case

HEIGHT = 470
PANELS = ("puissance", "prix", "stock")
_SIZE = 15  # graduations : trois panneaux dans une colonne
_TOPS, _HEIGHTS = (24, 220, 350), (168, 98, 64)
_GRID_LINE = "rgba(28, 34, 48, 0.16)"
_DOTS = [3, 3]


def _steps(values) -> list[list[float]]:
    """Courbe en escalier, une marche par heure [t, t+1]."""
    v = [float(x) for x in values]
    return [[t, x] for t, x in enumerate([*v, v[-1]])]


def _bar(key: str, name: str, values) -> dict:
    """Barres horaires empilées d'un moyen : aplat, ou hachures pour l'effacement."""
    style = {"color": COLORS[key]}
    if key in HATCHED:
        style = {
            "color": "#fff",
            "decal": {
                "color": COLORS[key],
                "symbol": "rect",
                "dashArrayX": [1, 0],
                "dashArrayY": [2, 4],
                "rotation": -np.pi / 4,
            },
        }
    return {
        "id": name,
        "type": "bar",
        "stack": "puissance",
        "xAxisIndex": 3,  # catégories, une par heure
        "yAxisIndex": 0,
        "barCategoryGap": "0%",
        "silent": True,
        "z": 1,
        "itemStyle": style,
        "data": list(values),
    }


def _hour_tips(case: Case, r: pd.DataFrame, answer: bool, bounds: list) -> list[dict]:
    """Zones de survol, une par heure et par panneau : le bilan de l'heure."""
    rows = [("demande", "Demande", "GW", 1)]
    if answer:
        rows += [(m, LABELS[m], "GW", 1) for m in case.units["moyen"]]
        rows += [
            ("decharge", "Décharge", "GW", 1),
            ("charge", "Charge", "GW", 1),
            ("prix", "Prix", "€/MWh", 0),
            ("etat_charge", "Énergie en début d'heure", "GWh", 1),
        ]
    zones = []
    for grid, (low, high) in enumerate(bounds):
        items = []
        for t, row in enumerate(r.to_dict("records")):
            lines = [
                f"{name} : {fr(row[c], digits)}{NNBSP}{unit}"
                for c, name, unit, digits in rows
                if c in ("demande", "prix", "etat_charge") or abs(row[c]) > 1e-6
            ]
            tip = f"<b>{t}{NNBSP}h à {t + 1}{NNBSP}h</b><br>" + "<br>".join(lines)
            items.append(box(t, t + 1, low, high, "#fff", 0.001, tip))
        zones.append({**boxes(items, grid=grid, z=8), "id": f"survol-{grid}", "animation": False})
    return zones


def _frames(highlights) -> list[dict]:
    """Cadres (panneau, heure début, heure fin, bas, haut) de la réponse."""
    return [
        {
            **boxes([box(t0 - 0.1, t1 + 0.1, y0, y1, HIGHLIGHT)], grid=PANELS.index(panel), z=9),
            "id": f"cadre-{panel}-{t0}",
            "renderItem": "fn:cadre",
        }
        for panel, t0, t1, y0, y1 in highlights
    ]


def _state(case: Case, r: pd.DataFrame, answer: bool, highlights=()) -> dict:
    """Graphique d'une étape : question (demande brute seule) ou réponse."""
    b, hours = case.battery, len(r)
    costs = case.units["cout_variable"]
    bounds = [
        # Bornes paires : graduations tous les 2 GW, zéro compris
        (-2 * np.ceil((b.power + 0.5) / 2), 2 * np.ceil((r["demande"].max() + b.power) / 2)),
        (float(costs.min()) - 10, float(costs.max()) + 10),
        (0.0, b.energy * 1.25),
    ]
    series = []
    if answer:
        series += [_bar(m, m, r[m]) for m in case.units["moyen"]]
        series += [
            _bar("stockage", "decharge", r["decharge"]),
            _bar("stockage", "charge", -r["charge"]),
            line(
                _steps(r["demande"] + r["charge"]),
                TEXT,
                2.6,
                name="demande avec charge",
                step="end",
                z=5,
                id="demande-charge",
            ),
        ]
    series.append(
        line(
            _steps(r["demande"]),
            TEXT,
            2.2,
            name="demande brute",
            step="end",
            dash=_DOTS,
            z=5,
            id="demande",
        )
    )
    series += [
        line(
            [[0, u.cout_variable], [hours, u.cout_variable]],
            _shade(COLORS[u.moyen], -0.25),
            2,
            grid=1,
            z=4,
            id=f"cout-{u.moyen}",
        )
        for u in case.units.itertuples()
    ]
    full = [[0, b.energy], [hours, b.energy]]
    series.append(line(full, TEXT_LIGHT, 1.5, grid=2, dash=_DOTS, id="capacite"))
    if answer:
        series += [
            line(_steps(r["prix"]), TEXT, 2.8, grid=1, step="end", z=5, id="prix"),
            line(_steps(r["etat_charge"]), TEXT, 2.8, grid=2, step="end", z=5, id="stock"),
        ]
    series += [*_frames(highlights), *_hour_tips(case, r, answer, bounds)]

    # Grille par-dessus les barres (lecture des valeurs), sous les courbes
    common = {
        "z": 3,
        "axisLabel": {"fontSize": _SIZE},
        "splitLine": {"lineStyle": {"color": _GRID_LINE}},
        "axisLine": {"onZero": False},
    }
    x = [
        axis(
            grid=g,
            min=0,
            max=hours,
            interval=2,
            minorTick={"show": False, "splitNumber": 2},
            minorSplitLine={"show": True, "lineStyle": {"color": _GRID_LINE, "opacity": 0.6}},
            **common,
        )
        for g in range(3)
    ]
    for a in x:
        a["axisLabel"]["showMaxLabel"] = True
    for a in x[:2]:  # heures lues sous le dernier panneau
        a["axisLabel"]["show"] = False
    x[2] |= {"name": "heure", "nameLocation": "end", "nameGap": 8}
    x[2]["nameTextStyle"] = {"color": TEXT_LIGHT, "fontSize": _SIZE, "align": "right"}
    x[2]["nameTextStyle"] |= {"verticalAlign": "top", "padding": [24, 0, 0, 0]}
    x.append({"type": "category", "gridIndex": 0, "show": False, "data": list(range(hours))})
    intervals = (2, 10, b.energy / 2)
    y = [
        axis(
            grid=g,
            name=unit,
            name_gap=40,
            min=low,
            max=high,
            interval=step,
            **common,
        )
        for g, (unit, (low, high), step) in enumerate(
            zip(("GW", "€/MWh", "GWh"), bounds, intervals, strict=True)
        )
    ]
    y[0]["axisLabel"]["showMinLabel"] = False
    titles = ("Production et consommation", "Prix", "Énergie stockée")
    return _base(
        tooltip=tooltip(),
        title=[_title(t, 58, top - 24, 17) for t, top in zip(titles, _TOPS, strict=True)],
        legend=legend(
            ["demande brute", "demande avec charge"],
            top=None,
            bottom=0,
            itemWidth=34,
            itemHeight=2,
            textStyle={"fontSize": SIZE_AXIS - 1, "color": TEXT},
        ),
        grid=[
            {"left": 62, "right": 16, "top": t, "height": h}
            for t, h in zip(_TOPS, _HEIGHTS, strict=True)
        ],
        xAxis=x,
        yAxis=y,
        series=series,
    )


def storage_option(case: Case, result: pd.DataFrame, *highlights) -> list[dict]:
    """Empilement horaire, prix et énergie stockée, par étapes : la question (demande
    brute seule), le dispatch, puis une étape par groupe de cadres de `highlights`, qui
    s'ajoute aux précédents (cadres : comme `storage.dispatch_figure`).

    Infobulle : bilan de l'heure survolée (la seule demande tant que la question est posée).
    """
    options = [_state(case, result, answer=False), _state(case, result, answer=True)]
    shown = []
    for group in highlights:
        shown = [*shown, *group]
        options.append(_state(case, result, True, shown))
    return options
