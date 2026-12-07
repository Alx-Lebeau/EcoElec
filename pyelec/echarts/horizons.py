"""Graphiques ECharts des horizons d'échange : prévisions et délais de démarrage.

Mêmes données et mêmes figures que `pyelec.horizons` (versions matplotlib).
"""

import math

import pandas as pd

from pyelec.dispatch import DEMAND
from pyelec.echarts.core import (
    SIZE_AXIS,
    TEXT,
    TEXT_LIGHT,
    _base,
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
from pyelec.horizons import (
    DURATION_TICKS,
    FORECAST_SERIES,
    SPOT_LEAD_HOURS,
    relative_errors,
)
from pyelec.palette import color, label
from pyelec.schema import _shade

BAND = _shade(DEMAND, 0.86)


def forecast_errors_option(errors: pd.DataFrame) -> dict:
    """Erreur moyenne des prévisions selon l'échéance, du J-7 au J-1, base 100 au J-1.

    Comme `horizons.forecast_errors`. Infobulle : erreur dans l'unité de la variable
    et indice.
    """
    days = [int(d) for d in errors.index]
    index = relative_errors(errors)
    top = float(index.max().max()) * 1.18
    series = [
        boxes([box(0.5, 1.5, 0, top, BAND)]),
        texts([{"x": 1, "y": top, "text": "spot", "color": DEMAND, "pos": "bottom"}]),
    ]
    for col, (name, unit, c) in FORECAST_SERIES.items():
        series.append(line([[d, float(index.loc[d, col])] for d in days], c, width=3))
        series.append(
            marks(
                [[d, float(index.loc[d, col])] for d in days],
                c,
                size=9,
                tips=[
                    f"<b>{name}</b>, J-{d} : erreur de {fr(errors.loc[d, col], 1)} {unit}"
                    f" (indice {fr(index.loc[d, col])})"
                    for d in days
                ],
            )
        )
    # Noms au J-7 : la courbe la plus haute a son nom au-dessus, l'autre en dessous.
    far = max(days)
    highest = index.loc[far].idxmax()
    series.append(
        texts(
            [
                {"x": far, "y": float(index.loc[far, col]), "text": name, "color": c,
                 "pos": "top" if col == highest else "bottom", "distance": 10}
                for col, (name, _, c) in FORECAST_SERIES.items()
            ]
        )
    )  # fmt: skip
    return _base(
        grid={"left": 62, "right": 18, "top": 12, "bottom": 40},
        xAxis=axis(
            min=0,
            max=max(days) + 1,
            interval=1,
            inverse=True,
            split=False,
            formatter="fn:echeance",
            axisLabel={"showMinLabel": False, "showMaxLabel": False},
        ),
        yAxis=axis(
            name="Erreur, base 100 au J-1", name_gap=44, min=0, max=round(top), interval=100
        ),
        tooltip=tooltip("item"),
        series=series,
    )


def _log_minutes(minutes: float) -> float:
    return math.log10(minutes)


def start_up_option(times: pd.DataFrame) -> dict:
    """Délai de démarrage par filière (échelle logarithmique) et délai laissé par le
    marché spot entre l'enchère et la livraison.

    Comme `horizons.start_up_times`. Axe des abscisses : log10 des minutes, graduations
    de `DURATION_TICKS`. Infobulle : délais de la filière.
    """
    xmin, xmax = _log_minutes(0.5), _log_minutes(2880 * 4)
    n = len(times)
    lo, hi = (_log_minutes(h * 60) for h in SPOT_LEAD_HOURS)
    items, points, labels = [box(lo, hi, -1.1, n - 0.4, BAND)], [], []
    for y, (plant, row) in enumerate(times.iterrows()):
        c = color(plant)
        tip = f"<b>{label(plant)}</b> : {_duration(row.min_minutes)}"
        if row.max_minutes > row.min_minutes:
            tip += f" à {_duration(row.max_minutes)}"
            x0, x1 = _log_minutes(row.min_minutes), _log_minutes(row.max_minutes)
            items.append(box(x0, x1, y - 0.25, y + 0.25, _shade(c, 0.3), tip=tip))
        else:
            points.append(([_log_minutes(row.min_minutes), y], c, tip))
        if "froid" in row.etats:
            labels += [
                {"x": x0, "y": y, "text": "à chaud", "pos": "left", "bold": False,
                 "color": TEXT_LIGHT, "size": SIZE_AXIS},
                {"x": x1, "y": y, "text": "à froid", "pos": "right", "bold": False,
                 "color": TEXT_LIGHT, "size": SIZE_AXIS},
            ]  # fmt: skip
        labels.append(
            {"x": xmin, "y": y, "text": label(plant), "pos": "left", "color": TEXT, "bold": False}
        )
    ticks = [
        {"x": _log_minutes(m), "y": n - 0.4, "text": t, "pos": "bottom", "bold": False,
         "color": TEXT_LIGHT, "size": SIZE_AXIS}
        for m, t in DURATION_TICKS
    ]  # fmt: skip
    grid_lines = [
        segment(_log_minutes(m), -1.1, _log_minutes(m), n - 0.4, c="#e3e6eb", width=1)
        for m, _ in DURATION_TICKS
    ]
    series = [
        segments(grid_lines, z=0),
        boxes(items, z=2),
        *[marks([p], c, size=16, tips=[tip]) for p, c, tip in points],
        texts(labels + ticks),
        texts([{"x": (lo + hi) / 2, "y": -1.1, "text": "spot", "color": DEMAND, "pos": "bottom"}]),
    ]
    return _base(
        grid={"left": 118, "right": 18, "top": 8, "bottom": 62},
        xAxis=axis(
            name="Délai de démarrage",
            name_gap=38,
            min=xmin,
            max=xmax,
            labels=False,
            split=False,
            axisLine={"onZero": False},
        ),
        yAxis=axis(min=-1.1, max=n - 0.4, inverse=True, labels=False, split=False),
        tooltip=tooltip("item"),
        series=series,
    )


def _duration(minutes: float) -> str:
    """Durée lisible : minutes sous une heure, heures sous deux jours, jours au-delà."""
    if minutes < 60:
        return f"{fr(minutes)} min"
    if minutes < 2880:
        return f"{fr(minutes / 60, 0 if minutes % 60 == 0 else 1)} h"
    return f"{fr(minutes / 1440)} jours"
