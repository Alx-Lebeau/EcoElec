"""Deux pays reliés par une interconnexion : version ECharts de `two_zone_diagram`."""

import pandas as pd

from pyelec.dispatch import number
from pyelec.echarts.core import (
    NNBSP,
    TEXT,
    _base,
    box,
    boxes,
    fr,
    segment,
    segments,
    stage,
    texts,
    tooltip,
)
from pyelec.interconnection import (
    DEMAND,
    FLOW,
    ZONES,
    _block_colors,
    _label_height,
    equilibrium,
)

HEIGHT = 390
_CENTERS, _WIDTH = {"A": 2.6, "B": 8.4}, 2.0


def _demand(zone: str, y: float, text: str, dashed: bool) -> list[dict]:
    """Ligne de demande d'un pays et son nom, du côté extérieur."""
    x0, x1 = _CENTERS[zone] - _WIDTH / 2 - 0.25, _CENTERS[zone] + _WIDTH / 2 + 0.25
    x, pos = (x0, "left") if zone == "A" else (x1, "right")
    return [
        segments([segment(x0, y, x1, y, DEMAND, 3.5, "dashed" if dashed else None)]),
        texts([{"x": x, "y": y, "text": text, "pos": pos, "color": DEMAND}]),
    ]


def two_zone_option(fleet: pd.DataFrame, case: pd.Series, play=True) -> dict:
    """Merit orders des pays A et B empilés, demandes, flux et prix d'un cas.

    Ordre du raisonnement : les parcs, les demandes, l'échange, les demandes décalées du
    flux, les prix. `play` : phases animées (`core.stage`) parmi « parcs », « demandes »,
    « echange », « prix ». Infobulle : capacité et coût variable d'un moyen.
    """
    capacity = float(case["capacite_echange"])
    eq = equilibrium(fleet, case["demande_a"], case["demande_b"], capacity)
    colors = _block_colors(fleet)
    top = float(fleet.groupby("zone")["capacite"].sum().max())
    middle = sum(_CENTERS.values()) / 2
    traded = abs(eq.flow) > 1e-9
    demand = {"A": case["demande_a"], "B": case["demande_b"]}
    shift = {"A": eq.flow, "B": -eq.flow}

    title = "Interconnexion de capacité K" if capacity else "Pays isolés"
    headings = [(_CENTERS[z], f"Pays {z}") for z in ZONES] + [(middle, title)]
    blocks, names = [], []
    for z in ZONES:
        x, y = _CENTERS[z], 0.0
        for row in fleet[fleet["zone"] == z].itertuples():
            fill, ink = colors[row.cout_variable]
            y1 = y + row.capacite
            tip = (
                f"<b>{row.moyen}</b><br>{fr(row.capacite)}{NNBSP}GW"
                f" à {fr(row.cout_variable)}{NNBSP}€/MWh"
            )
            blocks.append(box(x - _WIDTH / 2, x + _WIDTH / 2, y + 0.03, y1 - 0.03, fill, 1, tip))
            names.append(
                {
                    "x": x,
                    "y": _label_height(y, y1, [demand[z], demand[z] + shift[z]]),
                    # « A1 » : A avec l'indice 1
                    "text": f"{{nom|{row.moyen[0]}}}{{indice|{row.moyen[1:]}}}"
                    f"   {{cout|{number(row.cout_variable)} €/MWh}}",
                    "color": ink,
                    "rich": {
                        "nom": {"fontSize": 22, "fontWeight": "bold", "color": ink},
                        "indice": {
                            "fontSize": 15,
                            "fontWeight": "bold",
                            "color": ink,
                            "verticalAlign": "bottom",
                        },
                        "cout": {"fontSize": 18, "color": ink},
                    },
                }
            )
            y = y1

    demands = [s for z in ZONES for s in _demand(z, demand[z], f"demande {z}", traded)]
    exchange = []
    if traded:
        d = 1 if eq.flow > 0 else -1
        exporter, importer = ZONES[::d]
        arrow = segments(
            [segment(middle - d * 1.3, top / 2, middle + d * 1.1, top / 2, FLOW, 12, arrow="fin")]
        )
        arrow["markLine"]["symbolSize"] = 34
        labels = [
            (0.7, f"export de {exporter} vers {importer}"),
            (-0.75, "flux = K" if eq.saturated else "flux < K"),
        ]
        exchange = [
            [
                arrow,
                texts(
                    [{"x": middle, "y": top / 2 + dy, "text": t, "color": FLOW} for dy, t in labels]
                ),
            ],
            [
                s
                for z in ZONES
                for s in _demand(
                    z,
                    demand[z] + shift[z],
                    f"demande {z} {'+' if shift[z] > 0 else '−'} flux",
                    False,
                )
            ],
        ]
    prices = [
        {"x": _CENTERS[z], "y": -0.6, "text": f"prix : {number(p)} €/MWh", "size": 21}
        for z, p in (("A", eq.price_a), ("B", eq.price_b))
    ]
    hidden = {"type": "value", "show": False}
    return _base(
        tooltip=tooltip(),
        grid={"left": 0, "right": 0, "top": 0, "bottom": 0},
        xAxis={**hidden, "min": -0.6, "max": 11.6},
        yAxis={**hidden, "min": -1.1, "max": top + 1.4},
        series=[
            texts(
                [
                    {"x": x, "y": top + 0.8, "text": t, "size": 23, "color": TEXT}
                    for x, t in headings
                ]
            ),
            *stage(
                [
                    ("parcs", [[boxes(blocks, enter="monte"), texts(names)]], 0),
                    ("demandes", [demands], 0),
                    ("echange", exchange, 900),
                    ("prix", [[texts(prices)]], 0),
                ],
                play,
            ),
        ],
    )
