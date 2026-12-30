"""Graphiques ECharts de l'équilibrage : réponse à la météo, erreurs de prévision, arrêt fortuit,
fréquence."""

from itertools import pairwise

import numpy as np
import pandas as pd

from pyelec.balancing import (
    FCR_FULL_MHZ,
    NOMINAL,
    REQUIRED,
    RESPONSES,
    forecast_gap_summary,
    frequency_drop,
    gap_values,
    mean_response,
    outage_summary,
)
from pyelec.echarts.core import (
    ACCENT,
    TEXT,
    TEXT_LIGHT,
    _base,
    _title,
    axis,
    box,
    boxes,
    fr,
    hatch,
    hatches,
    legend,
    line,
    marks,
    segment,
    segments,
    texts,
    tooltip,
)
from pyelec.figures import load_views
from pyelec.palette import color
from pyelec.reserves import activation_path
from pyelec.schema import _shade

COLD = "#3b5bdb"  # consommation, comme le nuage de `load_variability_option`
ALERT = "#dc2626"
CAPACITY = "#e07a1f"  # capacité réservée, comme dans les frises

RESERVES = {
    "fcr": "FCR, primaire",
    "afrr": "aFRR, secondaire",
    "mfrr": "mFRR, rapide",
    "rr": "RR, complémentaire",
}
MEANS = {
    "hydraulique": ("Hydraulique de lac", "hydraulique"),
    "tac": ("Turbine à gaz (TAC)", "tac"),
    "ccg": ("Cycle combiné (CCG)", "ccg"),
    "charbon": ("Charbon", "charbon-fioul"),
    "nucleaire": ("Nucléaire, limite technique", "nucleaire"),
    "nucleaire-france": ("Nucléaire, réglage en France", "nucleaire"),
}


def _cloud(points: list, c: str, grid: int, size: float = 4, opacity: float = 0.35) -> dict:
    return {
        "type": "scatter",
        "xAxisIndex": grid,
        "yAxisIndex": grid,
        "symbolSize": size,
        "silent": True,
        "tooltip": {"show": False},
        "itemStyle": {"color": c, "opacity": opacity},
        "data": points,
    }


def weather_response_option(
    load: pd.DataFrame, temperature: pd.DataFrame, response: pd.DataFrame, every: int = 5
) -> dict:
    """Consommation selon la température, éolien selon le vent, solaire selon le rayonnement.

    `load`, `temperature` : voir `pyelec.figures.load_views` (jours ouvrés, droite ajustée
    sous 15 °C). `response` : `balancing.load_weather_response`, une heure sur `every`
    dessinée. Les moyennes par classe portent sur toutes les heures.
    """
    v = load_views(load, temperature)
    days = v["both"][v["weekday"]]
    x0, x1 = v["fit_x"]
    fit = [[x, v["slope"] * x + v["intercept"]] for x in (x0, x1)]
    series = [
        _cloud(days[["temperature_c", "gw"]].round(1).to_numpy().tolist(), COLD, 0, 6, 0.55),
        line(fit, TEXT, grid=0),
    ]
    for grid, (plant, (driver, output, _)) in enumerate(RESPONSES.items(), start=1):
        sample = response.iloc[::every]
        if plant == "solaire":
            sample = sample[sample[driver] > 0]  # sans les nuits
        mean = mean_response(response, plant)
        series += [
            _cloud(sample[[driver, output]].to_numpy().tolist(), color(plant), grid),
            line([[float(x), round(float(y), 2)] for x, y in mean.items()], TEXT, grid=grid),
        ]
    names = [
        ("Consommation (GW)", "température du jour (°C)"),
        ("Production éolienne (GW)", "vent à 100 m (m/s)"),
        ("Production solaire (GW)", "rayonnement (W/m²)"),
    ]
    lefts = ("4%", "38%", "71%")
    return _base(
        animation=False,
        title=[_title(name, left, 0, 21) for (name, _), left in zip(names, lefts)],
        grid=[{"left": left, "width": "27%", "top": 40, "bottom": 58} for left in lefts],
        xAxis=[
            axis(grid=i, name=name, split=False, scale=i == 0, **limits)
            for i, ((_, name), limits) in enumerate(
                zip(names, ({}, {}, {"max": 950, "interval": 250}))
            )
        ],
        yAxis=[axis(grid=i, scale=i == 0) for i in range(3)],
        series=series,
    )


# Grandeur → (nom, couleur), de haut en bas
GAPS = {
    "conso": ("Consommation", COLD),
    "eolien": ("Éolien", color("eolien")),
    "solaire": ("Solaire (jour)", color("solaire")),
    "residuelle": ("Consommation résiduelle", TEXT),
}


# Lecture du signe des écarts : (au-dessus de zéro, en dessous)
SIGNS = (
    (
        "besoin surestimé (trop de consommation ou\ntrop peu de renouvelables prévues) :\n"
        "système trop long, à ajuster à la baisse"
    ),
    (
        "besoin sous-estimé (trop peu de consommation ou\ntrop de renouvelables prévues) :\n"
        "système trop court, à ajuster à la hausse"
    ),
)


def _bubbles(items: list[dict], grid: int = 0) -> dict:
    """Bulles de texte (éléments de `texts`, leur couleur sert de bordure)."""
    series = texts([{"size": 15, "bold": False, **it} for it in items], grid, z=12)
    for it, d in zip(items, series["data"]):
        d["label"].update(backgroundColor="rgba(255,255,255,0.92)", borderColor=it["color"],
                          borderWidth=1.2, borderRadius=7, padding=[5, 9])  # fmt: skip
    return series


def _stack_top(parts: list[pd.Series]) -> float:
    """Plus haute pile de contributions, vers le haut ou vers le bas (GW)."""
    data = pd.concat(parts, axis=1)
    return float(max(data.clip(lower=0).sum(axis=1).max(), -data.clip(upper=0).sum(axis=1).min()))


def forecast_gaps_option(
    gaps: pd.DataFrame, start: str, days: int = 7, width: float = 0.5, limit: float = 6
) -> dict:
    """Erreurs de prévision de la veille : une semaine en série, l'année en distribution.

    `gaps` : `balancing.load_forecast_gaps`. Partout, la contribution à l'erreur sur la
    consommation résiduelle (`balancing.gap_values`). À gauche, à partir du jour `start`,
    contributions empilées et total en trait noir. À droite, part des heures par classe de
    `width` GW, même échelle pour les quatre grandeurs ; au-delà de ± `limit` GW, non dessiné.
    """
    first = pd.Timestamp(start, tz=gaps.index.tz)
    hours = pd.date_range(first, periods=24 * days, freq="h")
    week = gaps.reindex(hours)
    n = len(GAPS)
    series = [
        {
            "type": "bar",
            "stack": "erreur",
            "barCategoryGap": "0%",
            "silent": True,
            "tooltip": {"show": False},
            "itemStyle": {"color": c},
            "data": [None if pd.isna(v) else round(float(v), 2) for v in values],
        }
        for name, (_, c) in GAPS.items()
        if name != "residuelle"
        for values in [-week[name] if name != "conso" else week[name]]
    ]
    total = [None if pd.isna(v) else round(float(v), 2) for v in week["residuelle"]]
    series.append(line(total, TEXT, 2.5, z=5))
    # Marge au-dessus et en dessous des barres, pour les bulles
    reach = 2 * np.ceil(_stack_top([week["conso"], -week["eolien"], -week["solaire"]]) / 2 + 0.8)
    series.append(
        _bubbles([
            {"x": 1, "y": reach, "text": SIGNS[0], "color": COLD, "align": "left",
             "valign": "top"},
            {"x": len(hours) - 2, "y": -reach, "text": SIGNS[1], "color": ALERT, "align": "right",
             "valign": "bottom"},
        ])
    )  # fmt: skip

    summary = forecast_gap_summary(gaps)
    edges = np.arange(-limit - width / 2, limit + width, width)
    middles = (edges[:-1] + edges[1:]) / 2
    shares = {}
    for name in GAPS:
        values = gap_values(gaps, name).dropna()
        shares[name] = 100 * np.histogram(values, edges)[0] / len(values)
    top = max(s.max() for s in shares.values()) * 1.1
    for i, (name, (label, c)) in enumerate(GAPS.items(), start=1):
        low, high = summary.loc[name, ["low", "high"]]
        series += [
            {
                "type": "bar",
                "xAxisIndex": i,
                "yAxisIndex": i,
                "barCategoryGap": "8%",
                "silent": True,
                "tooltip": {"show": False},
                "itemStyle": {"color": c},
                "data": [round(float(v), 2) for v in shares[name]],
            },
            texts([
                {"x": 0, "y": top, "text": label, "color": c, "align": "left",
                 "valign": "top", "size": 18},
                {"x": len(middles) - 1, "y": top, "color": c, "align": "right",
                 "valign": "top", "size": 18, "bold": False,
                 "text": f"{fr(low, 1)} à +{fr(high, 1)}".replace("-", "−")},
            ], grid=i),
        ]  # fmt: skip
    row, gap = 66, 11
    tops = [44 + i * (row + gap) for i in range(n)]
    labels = [f"{h:%d/%m}" for h in hours]
    return _base(
        animation=False,
        title=[
            _title("Prévision J-1 − réalisé, une semaine (GW)", "4%", 0, 21),
            _title("Distribution, plage à 90 % (GW)", "62%", 0, 21),
        ],
        grid=[
            {"left": "4%", "width": "53%", "top": 44, "bottom": 30},
            *({"left": "62%", "width": "36%", "top": t, "height": row} for t in tops),
        ],
        xAxis=[
            axis("category", 0, split=False, data=labels,
                 axisLabel={"interval": 23, "align": "left"}, axisLine={"onZero": True},
                 position="bottom"),
            *(
                axis("category", i, split=False, labels=i == n,
                     data=[fr(m, 0) if m % 2 == 0 else "" for m in middles],
                     axisLabel={"interval": 0})
                for i in range(1, n + 1)
            ),
        ],
        yAxis=[
            axis(grid=0, min=-reach, max=reach, interval=2, axisLabel={"showMinLabel": False}),
            *(axis(grid=i, labels=False, split=False, min=0, max=top, axisLine={"show": False})
              for i in range(1, n + 1)),
        ],
        series=series,
    )  # fmt: skip


def imbalance_option(parts: pd.DataFrame) -> dict:
    """Écart au programme de la veille : erreurs de prévision et panne empilées, total en noir.

    `parts` : `balancing.load_imbalance`.
    """
    names = {"conso": ("consommation", COLD), "eolien": ("éolien", GAPS["eolien"][1]),
             "solaire": ("solaire", GAPS["solaire"][1]),
             "panne": ("panne (Golfech 2)", ALERT)}  # fmt: skip

    def values(name):
        return [None if pd.isna(v) else round(float(v), 2) for v in parts[name]]

    reach = np.ceil(_stack_top([parts[k] for k in names]) + 0.9)
    hours = parts.index
    first = int(np.argmax(parts["panne"].to_numpy() < 0))
    series = [
        {
            "type": "bar",
            "name": label,
            "stack": "ecart",
            "barCategoryGap": "0%",
            "silent": True,
            "tooltip": {"show": False},
            "itemStyle": {"color": c},
            "data": values(key),
        }
        for key, (label, c) in names.items()
    ]
    series += [
        line(values("total"), TEXT, 3, name="écart total", z=5),
        texts([
            {"x": first, "y": -reach, "text": "arrêt du réacteur", "color": ALERT, "size": 17,
             "align": "left", "valign": "bottom", "offset": [6, 0]},
        ]),
        segments([segment(first, -reach, first, 0, ALERT, 1.5, "dashed")]),
        _bubbles([
            {"x": 1, "y": reach, "text": "système trop long : ajuster à la baisse",
             "color": COLD, "align": "left", "valign": "top", "size": 16},
            {"x": 1, "y": -reach, "text": "système trop court : ajuster à la hausse",
             "color": ALERT, "align": "left", "valign": "bottom", "size": 16},
        ]),
    ]  # fmt: skip
    return _base(
        animation=False,
        legend=legend([*(label for label, _ in names.values()), "écart total"]),
        grid={"left": 66, "right": 14, "top": 38, "bottom": 30},
        xAxis=axis("category", split=False, data=[f"{h:%d/%m}" for h in hours],
                   axisLabel={"interval": 23, "align": "left"}, axisLine={"onZero": True},
                   position="bottom"),
        yAxis=axis(min=-reach, max=reach, interval=1, name="GW", name_gap=38,
                   axisLabel={"showMinLabel": False}),
        series=series,
    )  # fmt: skip


def outage_option(notices: pd.DataFrame, output: pd.Series) -> dict:
    """Arrêt fortuit : production du groupe, et retour annoncé version après version.

    Données : `balancing.load_outage`. À gauche, toute la série, en dates. À droite,
    en jours depuis l'arrêt : en abscisse la publication de chaque version, en ordonnée le retour qu'elle
    annonce. La diagonale est le temps qui passe : le groupe revient quand les annonces la
    rejoignent.
    """
    s = outage_summary(notices, output)
    start, day = s["start"], pd.Timedelta(days=1)
    last = 10
    power = [[f"{t:%Y-%m-%dT%H:%M}", float(v)] for t, v in output.items()]
    stop = f"{start:%Y-%m-%dT%H:%M}"
    said = [
        [(r.publication - start) / day, (r.fin_annoncee - start) / day]
        for r in notices.itertuples()
    ]
    tips = [
        f"<b>Version {i}</b>, publiée le {r.publication:%d/%m à %H:%M}<br>"
        f"retour annoncé le {r.fin_annoncee:%d/%m à %H:%M}"
        for i, r in zip(notices.index, notices.itertuples())
    ]
    days = {"split": False, "min": 0, "max": last, "interval": 2,
            "axisLabel": {"showMaxLabel": True}}  # fmt: skip
    return _base(
        animation=False,
        title=[
            _title("Production de Golfech 2 (MW)", "4%", 0, 21),
            _title("Retour annoncé (jours après l'arrêt)", "54%", 0, 21),
        ],
        grid=[
            {"left": "4%", "width": "43%", "top": 44, "bottom": 58},
            {"left": "54%", "width": "43%", "top": 44, "bottom": 58},
        ],
        xAxis=[
            axis("time", 0, split=False,
                 axisLabel={"formatter": "fn:jour-mois", "hideOverlap": True}),
            axis(grid=1, name="date de l'annonce (jours après l'arrêt)", **days),
        ],
        yAxis=[
            axis(grid=0, min=0, max=1500, interval=500, axisLine={"onZero": False},
                 formatter="fn:milliers"),
            axis(grid=1, min=0, max=last, interval=2, axisLine={"onZero": False}),
        ],
        tooltip=tooltip("item"),
        series=[
            segments([segment(stop, 0, stop, 1500, ALERT, 1.5, "dashed")]),
            line(power, color("nucleaire"), 4),
            texts([
                {"x": stop, "y": 1500, "text": "arrêt, sans préavis", "color": ALERT,
                 "pos": "left", "offset": [0, 12]},
            ]),
            segments([segment(0, 0, last, last, TEXT_LIGHT, 1.5, "dashed")], grid=1),
            line(said, ACCENT, 3, grid=1, step="end"),
            marks(said, ACCENT, 10, grid=1, tips=tips),
            texts([
                {"x": 6.2, "y": 4.6, "text": "temps écoulé", "color": TEXT_LIGHT,
                 "bold": False, "pos": "right"},
                {"x": s["days"], "y": s["days"], "text": "retour", "color": ACCENT,
                 "pos": "top", "distance": 10},
            ], grid=1),
        ],
    )  # fmt: skip


def frequency_option(night: pd.Series, month: pd.Series, every: int = 1) -> dict:
    """Fréquence du réseau : une heure autour d'un arrêt fortuit, et le mois en distribution.

    Données : `balancing.load_frequency`. À gauche, un point toutes les `every` secondes. À
    droite, part du temps par classe de fréquence, sur la même échelle verticale.
    """
    stamp = "%Y-%m-%dT%H:%M:%S"
    first, last = (f"{t:{stamp}}" for t in (night.index[0], night.index[-1]))
    curve = [[f"{t:{stamp}}", round(float(v), 4)] for t, v in night.iloc[::every].items()]
    drop, _ = frequency_drop(night)
    low = float(night[drop : drop + pd.Timedelta(minutes=1)].min())
    bottom, top, step = NOMINAL - 0.1, NOMINAL + 0.1, 0.005
    share = 100 * month / month.sum()
    bars = [
        box(0, round(float(v), 3), round(f - step / 2, 4), round(f + step / 2, 4), ACCENT, 0.75)
        for f, v in share.items()
        if bottom < f < top
    ]
    scale = {"min": bottom, "max": top, "interval": 0.05}
    labels = {"formatter": "fn:frequence", "showMaxLabel": True}
    most = float(share.max()) * 1.1
    return _base(
        animation=False,
        title=[
            _title("Nuit du 14 octobre 2026, chaque seconde (Hz)", "5%", 0, 21),
            _title("En octobre (part du temps)", "72%", 0, 21),
        ],
        grid=[
            {"left": "5%", "width": "62%", "top": 44, "bottom": 34},
            {"left": "72%", "width": "26%", "top": 44, "bottom": 34},
        ],
        xAxis=[
            axis("time", 0, split=False, min=first, max=last, maxInterval=15 * 60 * 1000,
                 minInterval=15 * 60 * 1000, axisLine={"onZero": False},
                 axisLabel={"formatter": "{H} h {mm}"}),
            axis(grid=1, split=False, labels=False, min=0, max=most, axisLine={"onZero": False}),
        ],
        yAxis=[axis(grid=0, axisLabel=labels, **scale),
               axis(grid=1, axisLabel={"show": False}, **scale)],
        series=[
            segments([segment(first, NOMINAL, last, NOMINAL, TEXT, 1.5)]),
            line(curve, ACCENT, 2, z=3),
            marks([[f"{drop:{stamp}}", round(float(night[drop]), 4)]], ALERT, 10),
            texts([
                {"x": f"{drop:{stamp}}", "y": low, "text": "Golfech 2 s'arrête", "color": ALERT,
                 "pos": "bottom", "distance": 8},
                {"x": first, "y": top, "text": "trop de production", "color": TEXT_LIGHT,
                 "align": "left", "valign": "top", "offset": [8, 4], "bold": False},
                {"x": first, "y": bottom, "text": "pas assez de production",
                 "color": TEXT_LIGHT, "align": "left", "valign": "bottom", "offset": [8, -4],
                 "bold": False},
            ]),
            boxes(bars, grid=1),
            segments([segment(0, NOMINAL, most, NOMINAL, TEXT, 1.5)], grid=1),
        ],
    )  # fmt: skip


def reserve_needs_option(needs: pd.DataFrame, profile: pd.DataFrame) -> dict:
    """Besoins de réserve de RTE : volumes par produit, et besoin de mFRR selon l'heure.

    Données : `balancing.load_reserve_needs` et `balancing.load_mfrr_profile` (hausse).
    """
    volumes = needs["besoin_mw"]
    names = [RESERVES[k] for k in volumes.index]
    bar = {"type": "bar", "silent": True, "tooltip": {"show": False},
           "itemStyle": {"color": CAPACITY}}  # fmt: skip
    label = {"show": True, "color": TEXT, "fontSize": 18, "fontWeight": "bold",
             "formatter": "fn:entier"}  # fmt: skip
    return _base(
        animation=False,
        title=[
            _title(f"Besoin à la hausse, {needs['annee'].iloc[0]} (MW)", "2%", 0, 21),
            _title("mFRR à la hausse, cible de l'hiver 2026-2027 (MW)", "54%", 0, 21),
        ],
        grid=[
            {"left": "17%", "width": "29%", "top": 44, "bottom": 34},
            {"left": "58%", "width": "40%", "top": 44, "bottom": 34},
        ],
        xAxis=[
            axis(grid=0, labels=False, split=False, min=0, max=1200, axisLine={"show": False}),
            axis("category", 1, split=False, axisLabel={"interval": 0},
                 data=[f"{a}-{b} h" for a, b in zip(profile["debut_h"], profile["fin_h"])]),
        ],
        yAxis=[
            axis("category", 0, split=False, data=names, inverse=True),
            axis(grid=1, min=0, max=2700, interval=1000, formatter="fn:milliers"),
        ],
        series=[
            {**bar, "barWidth": "58%", "label": {**label, "position": "right"},
             "data": [int(v) for v in volumes]},
            {**bar, "xAxisIndex": 1, "yAxisIndex": 1, "barWidth": "70%",
             "label": {**label, "position": "top"}, "data": [int(v) for v in profile["hausse_mw"]]},
        ],
    )  # fmt: skip


def capabilities_option(capabilities: pd.DataFrame) -> dict:
    """Puissance mobilisable en 30 secondes (FCR) et en 5 minutes (aFRR), par moyen.

    Données : `balancing.load_capabilities`. Barre pleine jusqu'à la valeur basse, claire
    jusqu'à la valeur haute. Pointillés : minimum exigé au raccordement (`balancing.REQUIRED`).
    """
    n, series = len(capabilities), []
    tops = {"fcr": 35, "afrr": 112}
    for i, reserve in enumerate(("fcr", "afrr")):
        items, notes = [], []
        for row, (key, r) in enumerate(capabilities.iterrows()):
            c = color(MEANS[key][1])
            low, high = r[f"{reserve}_min"], r[f"{reserve}_max"]
            y = n - 1 - row
            if pd.isna(low):
                notes.append({"x": 0, "y": y, "text": "pas de valeur comparable", "bold": False,
                              "color": TEXT_LIGHT, "align": "left", "size": 16,
                              "offset": [40, 0]})  # fmt: skip
                continue
            items.append(box(0, round(low, 2), y - 0.3, y + 0.3, c))
            items.append(box(round(low, 2), round(high, 2), y - 0.3, y + 0.3, c, 0.4))
            span = fr(high) if low == high else f"{fr(low)} à {fr(high)}"
            notes.append({"x": round(high, 2), "y": y, "text": f"{span} %", "align": "left",
                          "offset": [8, 0], "size": 17})  # fmt: skip
        limit = REQUIRED[reserve]
        series += [
            boxes(items, grid=i, z=3),
            segments([segment(limit, -0.6, limit, n - 0.4, ALERT, 1.5, "dashed")], grid=i),
            texts(notes, grid=i),
        ]
    labels = [{"x": 0, "y": n - 1 - k, "text": MEANS[key][0], "align": "right", "bold": False,
               "size": 18, "offset": [-10, 0]} for k, key in enumerate(capabilities.index)]  # fmt: skip
    series.append(texts(labels))
    return _base(
        animation=False,
        title=[
            _title("En 30 secondes", "24%", 0, 21),
            _title("En 5 minutes", "64%", 0, 21),
        ],
        grid=[
            {"left": "24%", "width": "33%", "top": 40, "bottom": 34},
            {"left": "64%", "width": "34%", "top": 40, "bottom": 34},
        ],
        xAxis=[
            axis(grid=i, min=0, max=tops[r], interval=step, axisLine={"onZero": False},
                 formatter="fn:pourcent")
            for i, (r, step) in enumerate((("fcr", 10), ("afrr", 25)))
        ],
        yAxis=[axis(grid=i, labels=False, split=False, min=-0.6, max=n - 0.4) for i in range(2)],
        series=series,
    )  # fmt: skip


def reserve_merit_option(
    fleet: pd.DataFrame, result: pd.DataFrame, price: float, stage: str
) -> dict:
    """Merit order de l'exemple de réserve, en trois temps (`stage`).

    `sans` : production seule. `gratuite` : la réserve, symétrique, toute sur le moyen
    marginal. `cout` : réserve répartie, et marge perdue (prix moins coût variable) sur la
    capacité retenue des moyens moins chers. Données : `reserves.dispatch_with_reserve`.
    """
    items, bands, notes, lines, x0 = [], [], [], [], 0.0
    top = 175
    for name, m in fleet.iterrows():
        cap, cv = float(m["capacite_gw"]), float(m["cout_variable"])
        p, r = float(result.loc[name, "production_gw"]), float(result.loc[name, "reserve_gw"])
        c = color(MEANS[name][1])
        items.append(box(x0, x0 + cap, 0, cv, c, 0.22))
        if p:
            items.append(box(x0, x0 + p, 0, cv, c))
            notes.append({"x": x0 + p / 2, "y": cv / 2, "text": f"{fr(p)} GW", "color": "#fff",
                          "size": 17})  # fmt: skip
        notes.append({"x": x0, "y": cv, "align": "left", "offset": [4, 0], "text": MEANS[name][0].split(" (")[0].split(",")[0],
                      "pos": "top", "bold": False, "size": 17, "color": TEXT_LIGHT})  # fmt: skip
        if r:
            bands += _bands(x0, p, r, cv, c)
            lost = price - cv
            if stage == "cout":
                label = f"{fr(r, 1)} GW"
                if lost > 0:
                    label += f"\n{fr(lost)} € perdus"
                notes.append({"x": x0 + p + r / 2, "y": price + 14, "text": label, "pos": "top",
                              "color": "#b45309", "size": 16, "distance": 4})  # fmt: skip
            if stage == "gratuite":
                y = cv * 0.3
                lines.append(segment(x0 + p - r, y, x0 + p + r, y, TEXT, 2, arrow="deux"))
                notes.append({"x": x0 + p, "y": y, "text": f"− {fr(r)} / + {fr(r)} GW", "pos": "top",
                              "size": 16, "color": TEXT, "bg": "#fff"})  # fmt: skip
        x0 += cap
    lines.append(segment(0, price, x0, price, ACCENT, 2, "dashed"))
    notes.append({"x": x0, "y": price, "text": f"prix spot\n{fr(price)} €/MWh", "pos": "top",
                  "align": "right", "color": ACCENT, "size": 16})  # fmt: skip
    return _base(
        animation=False,
        grid={"left": 70, "right": 18, "top": 18, "bottom": 46},
        xAxis=axis(min=0, max=x0, interval=5, split=False, name="Puissance (GW)", name_gap=30),
        yAxis=axis(min=0, max=top, interval=50, name="€/MWh", name_gap=46),
        series=[boxes(items), hatches(bands), segments(lines), texts(notes),
                *(_band_legend(0.6, 158, 10) if bands else [])],
    )  # fmt: skip


UP_OPACITY = 0.3  # fond de la réserve à la hausse, sur la capacité libre
LEGEND_GREY = "#64748b"


def _bands(x0: float, p: float, r: float, cv: float, c: str) -> list[dict]:
    """Réserve d'un moyen : à la baisse, hachures foncées sur sa production, qui reste
    pleine ; à la hausse, hachures de sa couleur sur sa capacité libre, qui reste pâle."""
    return [
        hatch(x0 + p - r, x0 + p, 0, cv, c, _shade(c, -0.4)),
        hatch(x0 + p, x0 + p + r, 0, cv, c, c, 0),
    ]


def _band_legend(x: float, y: float, h: float) -> tuple[dict, dict]:
    """Légende des deux bandes, en haut à gauche du merit order : (hachures, libellés)."""
    w = 1.6
    swatches = [
        hatch(x, x + w, y, y + h, LEGEND_GREY, _shade(LEGEND_GREY, -0.5)),
        hatch(x, x + w, y - 1.6 * h, y - 0.6 * h, LEGEND_GREY, LEGEND_GREY, UP_OPACITY),
    ]
    labels = [
        {"x": x + w, "y": y + h / 2, "text": "réserve à la baisse : sur la production", "pos": "right",
         "size": 15, "bold": False},
        {"x": x + w, "y": y - 1.1 * h, "text": "réserve à la hausse : sur la capacité libre",
         "pos": "right", "size": 15, "bold": False},
    ]  # fmt: skip
    return hatches(swatches, z=3), texts(labels)


def _short(name: str) -> str:
    """Nom court d'un moyen (« Cycle combiné », « Nucléaire »)."""
    return MEANS[name][0].split(" (")[0].split(",")[0]


def reserve_steps_options(
    fleet: pd.DataFrame, steps: list[dict], need: float, price: float
) -> list[dict]:
    """Remplissage de la réserve en plusieurs temps : merit order et jauge du besoin.

    Une option par étape de `reserves.allocation_steps`, toutes de même structure pour que
    `chart` anime le passage : mêmes séries, et dans chacune un élément par moyen, au même
    rang, vide quand il n'a rien à montrer. Les libellés fixes (noms, prix spot) sont dans
    une série à part, identique d'une étape à l'autre : ils ne bougent pas. Le moyen ajouté
    porte l'écart de sa production et de celle du moyen marginal. Flèche noire : la plage
    de réglage, de `p - r` à `p + r`.
    """
    order = [s["unit"] for s in steps[1:]]
    fixed, x0 = [], 0.0
    for name, m in fleet.iterrows():
        fixed.append({"x": x0, "y": float(m["cout_variable"]), "align": "left", "offset": [4, 0],
                      "text": _short(name), "pos": "top", "bold": False, "size": 17,
                      "color": TEXT_LIGHT})  # fmt: skip
        x0 += float(m["capacite_gw"])
    total = x0
    fixed.append({"x": total, "y": price, "text": f"prix spot\n{fr(price)} €/MWh", "pos": "top",
                  "align": "right", "color": ACCENT, "size": 16})  # fmt: skip
    legend_series = _band_legend(0.6, 158, 10)
    gauge_fixed = [
        {"x": 0.5, "y": need, "text": f"besoin {fr(need)} GW", "pos": "top", "size": 16,
         "color": "#b45309", "distance": 8},
    ]  # fmt: skip

    options = []
    for k, s in enumerate(steps):
        result = s["result"]
        items, bands, produced, held, arrows, x0 = [], [], [], [], [], 0.0
        for name, m in fleet.iterrows():
            cap, cv = float(m["capacite_gw"]), float(m["cout_variable"])
            p, r = float(result.loc[name, "production_gw"]), float(result.loc[name, "reserve_gw"])
            c, lost = color(MEANS[name][1]), price - cv
            shown_lost = lost if r and lost > 0 else 0
            items += [
                box(x0, x0 + cap, 0, cv, c, 0.22),
                box(x0, x0 + p, 0, cv, c),
            ]
            bands += _bands(x0, p, r, cv, c)
            text = ""
            if p:
                # tous les écarts depuis le départ, un par étape : « (+ 0,5 + 0,5) »
                text = f"{fr(p, 1 if p % 1 else 0)} GW"
                moves = []
                for a, b in pairwise(steps[: k + 1]):
                    delta = float(
                        b["result"].loc[name, "production_gw"]
                        - a["result"].loc[name, "production_gw"]
                    )
                    if abs(delta) > 1e-9:
                        moves.append(f"{'+' if delta > 0 else '−'} {fr(abs(delta), 1)}")
                if moves:
                    text += f"\n({' '.join(moves)})"
            produced.append(
                {"x": x0 + p / 2, "y": cv / 2, "text": text, "color": "#fff", "size": 17}
            )
            label = f"{fr(r, 1)} GW" + (f"\n{fr(lost)} € perdus" if shown_lost else "") if r else ""
            held.append({"x": x0 + p + r / 2, "y": price + 14, "text": label, "pos": "top",
                         "color": "#b45309", "size": 16, "distance": 4})  # fmt: skip
            arrow = segment(x0 + p - r, cv * 0.3, x0 + p + r, cv * 0.3, TEXT, 2, arrow="deux")
            if not r:  # flèche vide, gardée pour la structure
                arrow[0]["lineStyle"]["opacity"] = 0
                arrow[0]["symbol"] = arrow[1]["symbol"] = "none"
            arrows.append(arrow)
            x0 += cap

        # Jauge : part de chaque moyen, empilée dans l'ordre de sollicitation
        gauge, shares, seams, level = [box(0, 1, 0, need, "#e5e7eb")], [], [], 0.0
        for unit in order:
            r = float(result.loc[unit, "reserve_gw"])
            gauge.append(box(0, 1, level, level + r, color(MEANS[unit][1])))
            shares.append({"x": 1, "y": level + r / 2, "text": f"{_short(unit)} {fr(r, 1)}" if r else "",
                           "pos": "right", "size": 15, "bold": False})  # fmt: skip
            level += r
            seams.append(segment(0, level, 1, level, "#fff", 2))
        counter = {
            "x": 0.5,
            "y": need * 1.22,
            "text": f"{fr(s['filled'], 1)} / {fr(need)} GW",
            "size": 17,
        }
        options.append(
            _base(
                animation=True,
                animationDurationUpdate=900,
                grid=[
                    {"left": 70, "right": 250, "top": 18, "bottom": 46},
                    {"right": 150, "width": 46, "top": 18, "bottom": 46},
                ],
                xAxis=[
                    axis(min=0, max=total, interval=5, split=False, name="Puissance (GW)", name_gap=30),
                    axis(grid=1, min=0, max=1, labels=False, split=False, axisLine={"show": False}),
                ],
                yAxis=[
                    axis(min=0, max=175, interval=50, name="€/MWh", name_gap=46),
                    axis(grid=1, min=0, max=need * 1.3, labels=False, split=False,
                         axisLine={"show": False}),
                ],
                series=[
                    boxes(items),
                    hatches(bands),
                    segments([segment(0, price, total, price, ACCENT, 2, "dashed")]),
                    texts(fixed),
                    *legend_series,
                    segments(arrows, z=8),
                    texts(produced),
                    texts(held),
                    boxes(gauge, grid=1),
                    segments([*seams[:-1], segment(-0.15, need, 1.15, need, "#b45309", 2, "dashed")], grid=1),
                    texts([*gauge_fixed, counter], grid=1),
                    texts(shares, grid=1),
                ],
            )
        )  # fmt: skip
    return options


def position_steps_options(plant: pd.Series, steps: list[dict], direction: str) -> list[dict]:
    """Une centrale se met en position d'offrir de la réserve (`reserves.position_steps`).

    Colonne : production (pleine) dans la capacité (pâle), entre puissances minimale et
    maximale. Flèche à droite : la capacité constructive, de longueur fixe, rouge quand elle
    sort des limites. Accolade à gauche : l'énergie qui coûte, avec son montant. Même
    structure à chaque étape, pour l'animation.
    """
    top, floor = float(plant["puissance_max_mw"]), float(plant["puissance_min_mw"])
    r, up = float(plant["constructive_mw"]), direction == "hausse"
    c = color("ccg")
    left, right, arrow_x, brace_x = 0.25, 0.47, 0.51, 0.21
    limits = [
        segment(left - 0.02, top, 0.99, top, TEXT_LIGHT, 1.5, "dashed"),
        segment(left - 0.02, floor, 0.99, floor, TEXT_LIGHT, 1.5, "dashed"),
    ]
    limit_names = [
        {"x": 0.99, "y": y, "text": text, "pos": pos, "align": "right", "size": 15, "bold": False,
         "color": TEXT_LIGHT, "distance": 3}
        for y, text, pos in (
            (top, "puissance maximale", "bottom" if up else "top"),
            (floor, "puissance minimale", "bottom" if up else "top"),
        )
    ]  # fmt: skip

    def hide(item: list[dict], hidden: bool) -> list[dict]:
        if hidden:  # trait vide, gardé pour la structure
            item[0]["lineStyle"]["opacity"] = 0
            item[0]["symbol"] = item[1]["symbol"] = "none"
        return item

    options = []
    for s in steps:
        p, target, ready = float(s["power"]), s["target"], s["feasible"]
        end = p if target is None else float(target)
        held = r if ready else 0.0
        band = (
            hatch(left, right, p, p + held, c, c, 0)
            if up
            else hatch(left, right, p - held, p, c, _shade(c, -0.4))
        )
        text = ""
        if target is not None:
            sign = "+" if up else "−"
            text = f"{sign} {fr(r)} MW\n" + ("de réserve" if ready else "impossible")
        low, high = (p, p + r) if up else (0.0, p)  # énergie retenue, ou produite à perte
        paid = s["cost"] is not None
        solid = p - held if not up else p  # production hors bande hachurée
        options.append(
            _base(
                animation=True,
                animationDurationUpdate=900,
                grid={"left": 62, "right": 8, "top": 10, "bottom": 12},
                xAxis=axis(min=0, max=1, labels=False, split=False),
                yAxis=axis(min=0, max=540, interval=100, name="MW", name_gap=42),
                series=[
                    boxes([box(left, right, 0, top, c, 0.22), box(left, right, 0, p, c)]),
                    hatches([band]),
                    segments(limits, z=5),
                    texts(limit_names),
                    segments(
                        [hide(segment(arrow_x, p, arrow_x, end, TEXT if ready else ALERT, 3,
                                      arrow="fin"), target is None)],
                        z=8,
                    ),
                    texts([
                        {"x": arrow_x, "y": (p + end) / 2, "text": text, "pos": "right", "size": 16,
                         "color": TEXT if ready else ALERT, "distance": 9, "bg": "#fff" if text else "transparent"},
                        {"x": (left + right) / 2, "y": solid / 2, "text": f"{fr(p)} MW" if p else "",
                         "color": "#fff", "size": 17},
                        {"x": (left + right) / 2, "y": top / 2, "text": "" if p else "à l'arrêt",
                         "color": TEXT_LIGHT, "size": 17},
                    ]),
                    segments([hide(segment(brace_x, low, brace_x, high, CAPACITY, 5), not paid)], z=7),
                    texts([
                        {"x": brace_x, "y": (low + high) / 2, "pos": "left", "size": 17,
                         "color": "#b45309", "distance": 8, "bg": "#fff" if paid else "transparent",
                         "text": f"− {fr(s['cost'])} €\npar heure" if paid else ""},
                    ]),
                ],
            )
        )  # fmt: skip
    return options


def activation_steps_options(plant: pd.Series) -> list[dict]:
    """Réservation puis activation, vues d'une centrale : son programme, la bande qu'elle
    réserve autour, puis sa puissance, qui varie dans la bande (`reserves.activation_path`)."""
    top, floor = float(plant["puissance_max_mw"]), float(plant["puissance_min_mw"])
    r, path = float(plant["constructive_mw"]), activation_path(plant)
    base, end, c = top - r, float(path.index[-1]), color("ccg")

    def tag(series: dict, name: str) -> dict:
        return {"id": name, **series}

    fixed = [
        tag(segments([
            segment(0, top, end, top, TEXT_LIGHT, 1.5, "dashed"),
            segment(0, floor, end, floor, TEXT_LIGHT, 1.5, "dashed"),
        ]), "limites"),
        tag(line([[0, base], [end, base]], TEXT, 3), "programme"),
        tag(texts([
            {"x": end, "y": top, "text": "puissance maximale", "pos": "right", "size": 16,
             "bold": False, "color": TEXT_LIGHT},
            {"x": end, "y": floor, "text": "puissance minimale", "pos": "right", "size": 16,
             "bold": False, "color": TEXT_LIGHT},
            {"x": end, "y": base, "text": f"programme : {fr(base)} MW", "pos": "right", "size": 17},
        ]), "libelles"),
    ]  # fmt: skip
    band = [
        tag(boxes([box(0, end, base - r, top, CAPACITY, 0.2)], enter="fondu"), "bande"),
        tag(texts([
            {"x": end, "y": base + r / 2, "text": f"bande réservée :\n± {fr(r)} MW", "pos": "right",
             "size": 17, "color": "#b45309"},
        ]), "libelle-bande"),
    ]  # fmt: skip
    power = [
        tag(line([[float(t), round(float(p), 1)] for t, p in path.items()], c, 3.5, z=7,
                 animationDuration=3000), "puissance"),
        tag(texts([
            {"x": end, "y": base - r / 2, "text": "puissance produite,\nréserve activée",
             "pos": "right", "size": 17, "color": c},
        ]), "libelle-puissance"),
    ]  # fmt: skip
    return [
        _base(
            grid={"left": 66, "right": 210, "top": 12, "bottom": 52},
            xAxis=axis(min=0, max=end, interval=15, split=False, name="minutes", name_gap=28,
                       axisLabel={"showMaxLabel": True}),
            yAxis=axis(min=0, max=450, interval=100, name="MW", name_gap=42),
            series=series,
        )
        for series in (fixed, fixed + band, fixed + band + power)
    ]  # fmt: skip


def fcr_droop_option() -> dict:
    """Loi de réglage primaire : part de la réserve activée selon l'écart de fréquence.

    Proportionnelle à l'écart, toute la réserve à ± `balancing.FCR_FULL_MHZ`. Signe opposé :
    fréquence basse, la production monte.
    """
    full = FCR_FULL_MHZ
    edge = 1.5 * full
    step = full // 2
    points = [[-edge, 1], [-full, 1], [full, -1], [edge, -1]]
    return _base(
        animation=False,
        grid={"left": 64, "right": 16, "top": 14, "bottom": 52},
        xAxis=axis(min=-edge, max=edge, interval=step, split=False, name="écart de fréquence (mHz)",
                   name_gap=30, axisLine={"onZero": False}),
        yAxis=axis(min=-1.3, max=1.3, labels=False, split=False, name="puissance", name_gap=14,
                   axisLine={"onZero": False}),
        series=[
            segments([segment(-edge, 0, edge, 0, TEXT_LIGHT, 1), segment(0, -1.2, 0, 1.2, TEXT_LIGHT, 1)]),
            line(points, ACCENT, 3),
            texts([
                {"x": -full, "y": 1, "text": "toute la réserve, à la hausse", "pos": "right",
                 "size": 15, "bold": False, "offset": [4, -12]},
                {"x": full, "y": -1, "text": "à la baisse", "pos": "left", "size": 15,
                 "bold": False, "offset": [-4, 12]},
            ]),
        ],
    )  # fmt: skip
