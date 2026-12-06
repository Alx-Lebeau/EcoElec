"""Graphiques ECharts de l'étude de cas EnR et investissement.

Mêmes calculs et mêmes figures que `pyelec.case_study` (versions matplotlib du
poly et des TP).
"""

import numpy as np
import pandas as pd

from pyelec import investment
from pyelec.case_study import (
    SOLAR,
    THERMAL,
    Case,
    _breakeven,
    _price_label,
    base_technology,
)
from pyelec.echarts.core import (
    SIZE_AXIS,
    TEXT,
    _base,
    _title,
    axis,
    fr,
    hours_axis,
    legend,
    line,
    marks,
    segment,
    segments,
    texts,
    tooltip,
)
from pyelec.palette import color, label

HOURS = investment.HOURS
DARK = TEXT  # consommation, repères


def _sorted(values: np.ndarray, step: int = 6) -> list[list[float]]:
    """Courbe classée par ordre décroissant, un point toutes les `step` heures (poids)."""
    ldc = np.sort(np.asarray(values, float))[::-1]
    keep = np.unique(np.r_[np.arange(0, len(ldc), step), len(ldc) - 1])
    return [[int(i + 1), round(float(ldc[i]), 2)] for i in keep]


def _legend_inside(names: list[str], **extra) -> dict:
    """Légende verticale dans le cadre (coin à préciser par `extra`)."""
    style = {
        "orient": "vertical",
        "top": None,
        "left": None,
        "itemGap": 6,
        "backgroundColor": "rgba(255,255,255,0.85)",
        "textStyle": {"fontSize": 16, "color": TEXT},
    }
    return legend(names, **{**style, **extra})


def _hours_classed(grid: int = 0) -> dict:
    return hours_axis(grid, name="Heures de l'année, classées", name_gap=34)


# ---------------------------------------------------------------------------
# Données d'entrée


def solar_profile_option(solar_cf: pd.Series) -> dict:
    """Facteur de charge du solaire : moyenne de chaque jour sur l'année, et deux journées
    types (moyenne horaire de janvier et de juillet). Comme `case_study.solar_profile`."""
    c = color(SOLAR)
    daily = solar_cf.resample("D").mean() * 100
    mean = float(solar_cf.mean() * 100)
    days = [[d.strftime("%Y-%m-%d"), round(float(v), 1)] for d, v in daily.items()]
    series = [
        line(
            days,
            c,
            1,
            name="Moyenne du jour",
            area_to=0,
            area_opacity=0.35,
            tooltip="fn:pourcent",
            markLine={
                "silent": True,
                "symbol": "none",
                "animation": False,
                "lineStyle": {"color": DARK, "width": 1.3, "type": [5, 4]},
                "label": {
                    "position": "insideStartTop",
                    "formatter": "moyenne annuelle",
                    "color": DARK,
                    "fontSize": SIZE_AXIS,
                },
                "data": [{"yAxis": round(mean, 2)}],
            },
        ),
    ]
    hour_max = 0.0
    for month, dash, name in ((1, "dotted", "janvier"), (7, "solid", "juillet")):
        part = solar_cf[solar_cf.index.month == month]
        profile = part.groupby(part.index.hour).mean() * 100
        hour_max = max(hour_max, float(profile.max()))
        series.append(
            line(
                [[int(h), round(float(v), 1)] for h, v in profile.items()],
                c,
                2.5,
                name=name,
                grid=1,
                dash=dash,
                tooltip="fn:pourcent",
            )
        )
    ymax = float(np.ceil(daily.max() / 10 + 0.5) * 10)
    hour_ymax = float(np.ceil(hour_max / 10 + 0.5) * 10)
    return _base(
        title=[
            _title("Moyenne de chaque jour", 56, 0, 19),
            _title("Journée moyenne", "68%", 0, 19),
        ],
        legend=legend(["janvier", "juillet"], top=0, left=None, right=10),
        grid=[
            {"left": 56, "right": "38%", "top": 36, "bottom": 30},
            {"left": "68%", "right": 10, "top": 36, "bottom": 56},
        ],
        xAxis=[
            axis("time", 0, split=False, axisLabel={"formatter": "{MMM}", "hideOverlap": True}),
            axis(grid=1, name="Heure", name_gap=32, min=0, max=23, interval=6, split=False),
        ],
        yAxis=[
            axis(
                grid=0,
                name="Facteur de charge (%)",
                name_gap=40,
                min=0,
                max=ymax,
                axisLine={"show": False},
            ),
            axis(grid=1, min=0, max=hour_ymax, axisLine={"show": False}),
        ],
        tooltip=tooltip("axis"),
        series=series,
    )


def residual_duration_option(case: Case, solar_levels: tuple[float, ...]) -> dict:
    """Monotone de la consommation et des consommations résiduelles (consommation moins
    production solaire) pour plusieurs capacités solaires (GW). Comme
    `case_study.residual_duration`."""
    load = case.load.to_numpy(float)
    names = ["Consommation"]
    series = [line(_sorted(load), DARK, 2.5, name="Consommation", tooltip="fn:gw-0", z=4)]
    lowest = 0.0
    for s, alpha in zip(solar_levels, np.linspace(0.45, 1.0, len(solar_levels)), strict=True):
        residual = load - case.solar_cf.to_numpy(float) * s
        lowest = min(lowest, float(residual.min()))
        name = f"Résiduelle, {fr(s)} GW de solaire"
        names.append(name)
        series.append(
            line(_sorted(residual), color(SOLAR), 2, name=name, opacity=alpha, tooltip="fn:gw-0")
        )
    series.append(segments([segment(0, 0, HOURS, 0, "#9ca3af", 1)]))
    return _base(
        legend=_legend_inside(names, left=70, bottom=66),
        grid={"left": 56, "right": 16, "top": 14, "bottom": 56},
        xAxis=_hours_classed(),
        yAxis=axis(
            name="GW", name_gap=40, min=float(np.floor(lowest / 10) * 10), axisLine={"show": False}
        ),
        tooltip=tooltip("axis", axisPointer={"label": {"formatter": "fn:heures"}}),
        series=series,
    )


def solar_dispatch_option(hourly: pd.DataFrame, start: str, days: int = 7) -> dict:
    """Production empilée d'une semaine : solaire, nucléaire, CCG, TAC, délestage,
    écrêtement au-dessus, consommation en trait. Comme `case_study.dispatch_week`."""
    end = pd.Timestamp(start) + pd.Timedelta(days=days) - pd.Timedelta(hours=1)
    week = hourly.loc[start:end]
    stamps = week.index.strftime("%Y-%m-%d %H:%M").tolist()

    def data(values) -> list:
        return [[t, round(float(v), 2)] for t, v in zip(stamps, values, strict=True)]

    techs = [SOLAR, "nucleaire", "ccg", "tac", "delestage"]
    series = [
        line(
            data(week[f]),
            color(f),
            0,
            name=label(f),
            stack="production",
            area_to=0,
            area_color=color(f),
            tooltip="fn:gw-1",
        )
        | {"areaStyle": {"color": color(f), "opacity": 1}}
        for f in techs
    ]
    series.append(
        line(
            data(week["ecretement"]),
            color(SOLAR),
            0,
            name="Solaire écrêté",
            stack="production",
            tooltip="fn:gw-1",
        )
        | {"areaStyle": {"color": color(SOLAR), "opacity": 0.3}}
    )
    series.append(
        line(data(week["consommation"]), "#111827", 2, name="Consommation", z=5, tooltip="fn:gw-1")
    )
    names = [label(f) for f in techs] + ["Solaire écrêté", "Consommation"]
    return _base(
        legend=legend(names, itemGap=12, textStyle={"fontSize": 16, "color": TEXT}),
        grid={"left": 56, "right": 16, "top": 70, "bottom": 30},
        xAxis=axis(
            "time", split=False, axisLabel={"formatter": "fn:jour-mois", "hideOverlap": True}
        ),
        yAxis=axis(name="GW", name_gap=40, min=0, axisLine={"show": False}),
        tooltip=tooltip("axis"),
        series=series,
    )


# ---------------------------------------------------------------------------
# Profit, CO₂, consommation résiduelle, cannibalisation


def solar_price_duration_option(
    case: Case, hourly: pd.DataFrame, tech: str, cap: float = 300.0
) -> dict:
    """Monotone de prix écrêtée à `cap` €/MWh et coût variable de `tech` : l'aire entre
    les deux est sa rente inframarginale par MW. Comme `case_study.price_duration`."""
    prices = np.sort(hourly["prix"].to_numpy(float))[::-1]
    shown = np.minimum(prices, cap)
    cv = float(case.options.loc[tech, "cout_variable"])
    # Paliers : un point à chaque changement de prix (poids du JSON)
    change = np.r_[0, np.flatnonzero(np.abs(np.diff(shown)) > 1e-9) + 1]
    steps = [[int(i + 1), round(float(shown[i]), 2)] for i in change] + [
        [len(shown), round(float(shown[-1]), 2)]
    ]
    rent = [[x, max(y, cv)] for x, y in steps]
    name_rent = f"Rente inframarginale d'un MW de {label(tech).lower()}"
    name_cv = f"Coût variable {label(tech).lower()}"
    series = [
        line(rent, color(tech), 0, name=name_rent, step="end", area_to=cv, area_opacity=0.35, z=1),
        line(steps, "#111827", 1.8, name="Prix", step="end", tooltip="fn:eur-mwh", z=4),
        line([[0, cv], [HOURS, cv]], color(tech), 2, name=name_cv, dash=[6, 4], z=3),
    ]
    shed = int((prices >= case.voll).sum())
    if shed:
        series += [
            segments([segment(shed + 600, cap * 0.92, shed, cap, DARK, 1.3, arrow="fin")]),
            texts(
                [
                    {
                        "x": shed + 600,
                        "y": cap * 0.92,
                        "text": f"{shed} h au prix de la VOLL",
                        "pos": "right",
                        "bold": False,
                    }
                ]
            ),
        ]
    return _base(
        legend=_legend_inside(["Prix", name_cv, name_rent], right=20, top=70),
        grid={"left": 56, "right": 16, "top": 14, "bottom": 56},
        xAxis=_hours_classed(),
        yAxis=axis(
            name="€/MWh", name_gap=44, min=0, max=round(cap * 1.02), axisLine={"show": False}
        ),
        tooltip=tooltip("axis", axisPointer={"label": {"formatter": "fn:heures"}}),
        series=series,
    )


def co2_screening_option(case: Case, co2_price: float) -> dict:
    """*Screening curves* des filières thermiques (k€/MW/an) au prix du CO₂ du cas (trait
    plein) et à `co2_price` (tirets). Comme `case_study.co2_screening`."""
    h = np.arange(0, HOURS + 1, 120.0)
    high = case.with_co2(co2_price).options
    prices = ((case.attrs["prix_co2"], "solid"), (co2_price, [6, 4]))
    series, points, lines = [], [], []
    for (price, dash), options in zip(prices, (case.options, high), strict=True):
        for f in THERMAL:
            r = options.loc[f]
            data = [[float(x), round((r.cout_fixe + r.cout_variable * x) / 1000, 1)] for x in h]
            series.append(
                line(
                    data,
                    color(f),
                    2.6,
                    name=f"{label(f)}, CO₂ à {_price_label(price)} €/t",
                    dash=dash,
                    tooltip="fn:keur-mw",
                )
            )
        x = _breakeven(options, "ccg", "nucleaire")
        if 0 < x < HOURS:
            r = options.loc["nucleaire"]
            y = (r.cout_fixe + r.cout_variable * x) / 1000
            lines.append(segment(x, 0, x, y, DARK, 1.2, "dotted"))
            points.append([x, y])
    notes = []
    for f in THERMAL:
        r = high.loc[f]
        y_end = (r.cout_fixe + r.cout_variable * HOURS) / 1000
        notes.append(
            {"x": HOURS, "y": min(y_end, 1550), "text": label(f), "pos": "right", "color": color(f)}
        )
    keys = [f"CO₂ à {_price_label(p)} €/t" for p, _ in prices]
    series += [
        {
            "type": "line",
            "name": k,
            "data": [],
            "symbol": "none",
            "lineStyle": {"color": DARK, "width": 2.2, "type": dash},
            "itemStyle": {"color": DARK},
        }
        for k, (_, dash) in zip(keys, prices, strict=True)
    ]
    series += [segments(lines), marks(points, DARK, 8), texts(notes)]
    return _base(
        legend=_legend_inside(keys, left=72, top=20),
        grid={"left": 66, "right": 70, "top": 14, "bottom": 56},
        xAxis=hours_axis(name="Heures de fonctionnement par an", name_gap=34),
        yAxis=axis(name="k€/MW/an", name_gap=50, min=0, max=1600, axisLine={"show": False}),
        tooltip=tooltip("axis"),
        series=series,
    )


def residual_reading_option(case: Case, solar: float) -> dict:
    """Monotones de la consommation et de la consommation résiduelle avec `solar` GW, et
    lecture de la tranche de base sur chacune, à la durée d'équilibre entre la base et
    la semi-base. Comme `case_study.residual_reading`."""
    base = base_technology(case)
    hours = (
        _breakeven(case.options, "ccg", base)
        if base != "ccg"
        else _breakeven(case.options, "tac", "ccg")
    )
    load = case.load.to_numpy(float)
    residual = load - case.solar_cf.to_numpy(float) * solar
    names = ["Consommation", f"Résiduelle, {fr(solar)} GW de solaire"]
    series, lines, levels = [], [], []
    for values, c, name in ((load, DARK, names[0]), (residual, color(SOLAR), names[1])):
        series.append(line(_sorted(values), c, 2.4, name=name, tooltip="fn:gw-0"))
        levels.append(investment.level(np.sort(values)[::-1], hours))
        lines.append(segment(0, levels[-1], hours, levels[-1], c, 1.2, "dotted"))
    lines.append(segment(hours, 0, hours, 92, DARK, 1.4, [6, 4]))
    lines.append(segment(hours * 0.5, levels[0], hours * 0.5, levels[1], DARK, 1.6, arrow="deux"))
    notes = [
        {
            "x": hours * 0.5 + 150,
            "y": (levels[0] + levels[1]) / 2,
            "text": "tranche de base\nen moins",
            "pos": "right",
            "bold": False,
            "size": SIZE_AXIS,
        },
        {
            "x": hours + 120,
            "y": 88,
            "text": "durée d'équilibre\nsemi-base / base",
            "pos": "right",
            "valign": "top",
            "bold": False,
            "size": SIZE_AXIS,
        },
    ]
    series += [segments(lines), texts(notes)]
    return _base(
        legend=_legend_inside(names, left=70, bottom=66),
        grid={"left": 56, "right": 16, "top": 14, "bottom": 56},
        xAxis=_hours_classed(),
        yAxis=axis(name="GW", name_gap=40, min=0, max=92, axisLine={"show": False}),
        tooltip=tooltip("axis", axisPointer={"label": {"formatter": "fn:heures"}}),
        series=series,
    )


def solar_value_option(values: pd.DataFrame) -> dict:
    """Cannibalisation : valeur de marché du solaire selon sa capacité installée, à parc
    pilotable inchangé et adapté, face à son coût complet.

    `values` : `case_study.solar_values`. Comme `case_study.solar_value_curve`.
    """
    c = color(SOLAR)
    names = ["Valeur de marché, parc pilotable inchangé", "Valeur de marché, parc pilotable adapté"]
    full = float(values.attrs["cout_complet"])
    xmax = float(values.index[-1])
    series = [
        line(
            [[float(x), round(float(v), 1)] for x, v in values[col].items()],
            c,
            2.6,
            name=name,
            dash=dash,
            tooltip="fn:eur-mwh",
        )
        for col, name, dash in (
            ("parc_inchange", names[0], None),
            ("parc_adapte", names[1], [6, 4]),
        )
    ]
    series += [
        segments([segment(0, full, xmax, full, DARK, 1.4, "dotted")]),
        texts(
            [
                {
                    "x": xmax,
                    "y": full,
                    "text": "coût complet du solaire",
                    "pos": "top",
                    "align": "right",
                    "bold": False,
                    "size": SIZE_AXIS,
                }
            ]
        ),
    ]
    top = float(np.ceil(max(values.to_numpy().max(), full) / 10 + 0.5) * 10)
    return _base(
        legend=_legend_inside(names, left=70, bottom=66),
        grid={"left": 56, "right": 16, "top": 14, "bottom": 56},
        xAxis=axis(
            name="Capacité solaire installée (GW)", name_gap=34, min=0, max=xmax, split=False
        ),
        yAxis=axis(name="€/MWh", name_gap=44, min=0, max=top, axisLine={"show": False}),
        tooltip=tooltip("axis", axisPointer={"label": {"formatter": "fn:gw-capacite"}}),
        series=series,
    )
