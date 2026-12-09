"""Schémas de l'analyse économique (module cadre, court terme) : version ECharts.

Reprend les courbes stylisées de `pyelec.economie` (coût marginal, utilité
marginale, surplus, optimum, équilibre), mêmes textes, unités arbitraires : ni
source ni infobulle. Les figures matplotlib restent la version statique (poly).

Animation : chaque graphique se construit dans l'ordre du raisonnement (les
courbes, puis l'aire qu'elles délimitent, puis le point remarquable). Les aires
se découvrent de gauche à droite, MWh après MWh. Une slide qui reprend des courbes
déjà vues (`known=True`) les dessine sans animation : seul ce qu'elle ajoute
s'anime. Les PDF (decktape) capturent l'état final.
"""

import numpy as np

from pyelec import economie as e
from pyelec.echarts.core import TEXT, _base, line, marks, segment, segments, texts
from pyelec.schema import _shade

HEIGHT = 440  # hauteur d'un schéma en colonne de slide (55 % de la largeur)
_GRID = {"left": 80, "right": 24, "top": 16, "bottom": 62}


def _timing(delay: int | None, duration: int = 800) -> dict:
    """Animation d'une série : début `delay` (ms) ; None, dessinée d'emblée."""
    if delay is None:
        return {"animation": False}
    return {"animationDelay": delay, "animationDuration": duration, "animationEasing": "cubicOut"}


def _points(x, y) -> list:
    return [[round(float(a), 4), round(float(b), 4)] for a, b in zip(x, y)]


def _q(end: float, start: float = 0.0, n: int = 121) -> np.ndarray:
    return np.linspace(start, end, n)


def _curve(x, y, c: str, delay=0, duration: int = 900, **extra) -> dict:
    return line(_points(x, y), c, width=3.5, z=4, **_timing(delay, duration), **extra)


def _band(x, low, high, c: str, delay=0, duration: int = 900) -> dict:
    """Aire entre deux courbes (`low` peut être 0), découverte de gauche à droite."""
    x = np.asarray(x, float)
    low = np.broadcast_to(np.asarray(low, float), x.shape)
    high = np.broadcast_to(np.asarray(high, float), x.shape)
    return {
        "type": "custom",
        "renderItem": "fn:aire",
        "silent": True,
        "clip": True,
        "z": 1,
        "itemStyle": {"color": c},
        "data": _points(np.concatenate([x, x[::-1]]), np.concatenate([high, low[::-1]])),
        **_timing(delay, duration),
    }


def _text(x, y, s: str, ha="center", va="center", bold=False, **style) -> dict:
    """Texte placé comme `ax.text` (ha, va) ; `style` : clés de `core.texts`."""
    valign = {"center": "middle", "top": "top", "bottom": "bottom"}[va]
    return {"x": x, "y": y, "text": s, "align": ha, "valign": valign, "bold": bold, **style}


def _texts(items: list, delay=None) -> dict:
    return {**texts(items), **_timing(delay, 500)}


def _ticks(items: list, delay=None) -> dict:
    """Repères nommés sur les axes : (valeur, texte, axe "x" ou "y", couleur)."""
    data = []
    for value, name, axis, c in items:
        if axis == "x":
            data.append(_text(value, 0, name, va="top", color=c, size=20, offset=[0, 8]))
        else:
            data.append(_text(0, value, name, ha="right", color=c, size=20, offset=[-10, 0]))
    return _texts(data, delay)


def _guides(items: list, delay=None) -> dict:
    """Pointillés vers les axes, seuils, flèches : résultats de `core.segment`."""
    s = segments(items)
    s["markLine"].update(_timing(delay, 400))
    return s


def _dot(x, y, delay=None) -> dict:
    return {**marks([[x, y]], size=13), **_timing(delay, 400)}


def _option(
    series: list, xlabel: str, ylabel: str, xmax=e.Q_MAX, ymax=e.Y_MAX, ylabel_x: float = 0.0
) -> dict:
    """Schéma : axes sans graduations, flèches au bout, titres d'axes, pas d'infobulle.

    `ylabel_x` : position du nom de l'axe des ordonnées (fraction de la largeur).
    """
    xmax, ymax = xmax * 1.08, ymax * 1.08
    axis = {
        "type": "value",
        "min": 0,
        "axisTick": {"show": False},
        "axisLabel": {"show": False},
        "splitLine": {"show": False},
        "axisLine": {
            "show": True,
            "onZero": False,
            "symbol": ["none", "arrow"],
            "symbolSize": [10, 14],
            "lineStyle": {"color": TEXT, "width": 1.5},
        },
    }
    names = _texts(
        [
            _text(xmax, 0, xlabel, ha="right", va="top", offset=[0, 30]),
            _text(ylabel_x * xmax, ymax, ylabel, ha="left", va="top", offset=[14, 0]),
        ]
    )
    return _base(
        tooltip={"show": False},
        grid=_GRID,
        xAxis={**axis, "max": xmax},
        yAxis={**axis, "max": ymax},
        series=[*series, names],
    )


def _curves(voll: bool, delay=0) -> list:
    """Coût marginal et utilité marginale, avec leurs libellés."""
    q, qu = _q(e.Q_MAX), _q(e._utility_end(voll))
    after = None if delay is None else delay + 600
    series = [
        _curve(q, e.marginal_cost(q), e.SUPPLY, delay),
        _curve(qu, e.marginal_utility_curve(qu, voll), e.DEMAND, delay),
    ]
    if voll:
        labels = [
            _text(0.92, 0.45, "coût\nmarginal", ha="left", color=e.SUPPLY, bold=True),
            _text(
                0.02,
                e.VOLL + 0.03,
                "utilité marginale",
                ha="left",
                va="bottom",
                color=e.DEMAND,
                bold=True,
            ),
        ]
        series.append(_ticks([(e.VOLL, "VOLL", "y", e.DEMAND)], after))
    else:
        labels = [
            _text(0.97, 0.86, "coût marginal", ha="right", va="bottom", color=e.SUPPLY, bold=True),
            _text(
                0.05,
                float(e.marginal_utility_curve(0.05)) + 0.03,
                "utilité marginale",
                ha="left",
                va="bottom",
                color=e.DEMAND,
                bold=True,
            ),
        ]
    return [*series, _texts(labels, after)]


def fixed_and_variable_costs_option() -> dict:
    """Coût total annuel d'une centrale : les coûts fixes, puis les coûts variables par-dessus."""
    cf, cv = 0.35, 0.5
    q = _q(e.Q_MAX, n=2)
    return _option(
        [
            _band(q, 0, cf, _shade(e.SUPPLY, 0.75), delay=0),
            _texts([_text(0.5, cf / 2, "Coûts fixes : payés même à l'arrêt")], 500),
            _band(q, cf, cf + cv * q, _shade(e.SUPPLY, 0.45), delay=1100),
            _curve(q, cf + cv * q, e.SUPPLY, delay=1100),
            _texts(
                [_text(0.68, cf + 0.12, "Coûts variables :\nproportionnels\nà la production")], 1800
            ),
            _guides([segment(0.13, 0.69, 0.3, cf + cv * 0.3, c=e.TEXT_LIGHT, arrow="fin")], 2200),
            _texts([_text(0.02, 0.76, "pente : coût variable\n(€/MWh)", ha="left", size=18)], 2200),
        ],
        "Production sur l'année (MWh)",
        "Coût total (€)",
    )


def short_run_marginal_cost_option(quantity: float = 0.6) -> dict:
    """Coût marginal de court terme, puis l'aire dessous jusqu'à q : le coût C(q)."""
    q, inside = _q(e.CAPACITY), _q(quantity)
    cm = float(e.marginal_cost(quantity))
    cap = e.CAPACITY
    return _option(
        [
            _curve(q, e.marginal_cost(q), e.SUPPLY, delay=0),
            _guides(
                [
                    segment(
                        cap,
                        float(e.marginal_cost(cap)),
                        cap,
                        e.Y_MAX * 1.05,
                        width=2,
                        dash="dashed",
                    )
                ],
                600,
            ),
            _texts(
                [
                    _text(cap - 0.02, 1.0, "capacité\ndu parc", ha="right", va="top"),
                    _text(
                        0.5,
                        0.42,
                        "coût marginal",
                        ha="right",
                        va="bottom",
                        color=e.SUPPLY,
                        bold=True,
                    ),
                ],
                600,
            ),
            _band(inside, 0, e.marginal_cost(inside), _shade(e.SUPPLY, 0.7), delay=1200),
            _texts(
                [
                    _text(
                        quantity * 0.6,
                        0.04,
                        "C(q)",
                        va="bottom",
                        size=21,
                        bold=True,
                        color=_shade(e.SUPPLY, -0.4),
                    )
                ],
                1800,
            ),
            _guides(
                [
                    segment(quantity, 0, quantity, cm, c=e.TEXT_LIGHT, width=1.6, dash="dotted"),
                    segment(0, cm, quantity, cm, c=e.TEXT_LIGHT, width=1.6, dash="dotted"),
                ],
                2000,
            ),
            _dot(quantity, cm, 2000),
            _ticks([(quantity, "q", "x", TEXT), (cm, "Cm(q)", "y", TEXT)], 2000),
        ],
        "Production (MWh)",
        "€/MWh",
    )


def long_run_marginal_cost_option() -> dict:
    """Coût marginal de long terme CV + CF/h : le coût variable, puis la part des coûts fixes.

    Comme la figure matplotlib, la courbe part de l'axe des ordonnées et sort par le haut.
    """
    cf, cv = 455.0, 0.25
    h = np.geomspace(e.HOURS / 200, e.HOURS, 200)
    lrmc = cv + cf / h
    return _option(
        [
            _band(h, 0, cv, _shade(e.SUPPLY, 0.45), delay=0),
            _texts([_text(4700, cv / 2, "coût variable :\nle seul compté à court terme")], 500),
            _band(h, cv, lrmc, _shade(e.SUPPLY, 0.78), delay=1100, duration=1200),
            _curve(h, lrmc, e.SUPPLY, delay=1100, duration=1200),
            _texts([_text(1150, 0.36, "part des\ncoûts fixes", ha="left")], 1800),
            _guides(
                [
                    segment(1600, 0.85, 900, cv + cf / 900, c=e.TEXT_LIGHT, arrow="fin"),
                    segment(
                        e.HOURS * 0.8, 0.53, e.HOURS, cv + cf / e.HOURS, c=e.TEXT_LIGHT, arrow="fin"
                    ),
                ],
                2300,
            ),
            _texts(
                [
                    _text(
                        1500,
                        0.98,
                        "à la pointe :\npeu d'heures,\nMWh très cher",
                        ha="left",
                        va="top",
                    ),
                    _text(e.HOURS * 0.8, 0.55, "en ruban :\ntoute l'année", va="bottom"),
                ],
                2300,
            ),
        ],
        "Durée de la hausse de demande (h/an)",
        "€/MWh",
        xmax=e.HOURS,
        ylabel_x=0.1,  # la courbe sort par le haut, près de l'axe
    )


def marginal_utility_option(voll: bool = False, quantity: float = 0.55) -> dict:
    """Utilité marginale, puis l'aire dessous : l'utilité totale."""
    q = _q(e._utility_end(voll))
    um = e.marginal_utility_curve(q, voll)
    series = [_curve(q, um, e.DEMAND, delay=0)]
    if voll:
        series += [
            _ticks([(e.VOLL, "VOLL", "y", e.DEMAND)], 600),
            _texts(
                [
                    _text(
                        0.03,
                        e.VOLL - 0.04,
                        "usages non flexibles :\nvalorisés à la VOLL",
                        ha="left",
                        va="top",
                    ),
                    _text(0.75, 0.55, "usages\nflexibles", ha="left"),
                ],
                600,
            ),
            _band(q, 0, um, _shade(e.DEMAND, 0.85), delay=1200),
        ]
    else:
        inside = _q(quantity)
        uq = float(e.marginal_utility_curve(quantity))
        series += [
            _texts(
                [
                    _text(
                        0.6,
                        float(e.marginal_utility_curve(0.6)) + 0.06,
                        "utilité marginale",
                        ha="left",
                        va="bottom",
                        color=e.DEMAND,
                        bold=True,
                    )
                ],
                600,
            ),
            _band(inside, 0, e.marginal_utility_curve(inside), _shade(e.DEMAND, 0.85), delay=1200),
            _guides(
                [segment(quantity, 0, quantity, uq, c=e.TEXT_LIGHT, width=1.6, dash="dotted")], 1200
            ),
            _ticks([(quantity, "q", "x", TEXT)], 1200),
        ]
    series.append(_texts([_text(0.3, 0.3, "utilité totale\n(€)", size=20)], 1800))
    return _option(series, "Consommation (MWh)", "€/MWh")


def welfare_option(quantity: float = 0.4, voll: bool = False, known: bool = False) -> dict:
    """Surplus social pour une quantité donnée : l'aire entre les deux courbes jusqu'à q."""
    q = _q(quantity)
    t = 0 if known else 900
    return _option(
        [
            *_curves(voll, None if known else 0),
            _band(
                q,
                e.marginal_cost(q),
                e.marginal_utility_curve(q, voll),
                _shade(e.WELFARE, 0.75),
                delay=t,
            ),
            _guides(
                [
                    segment(
                        quantity,
                        0,
                        quantity,
                        float(e.marginal_cost(quantity)),
                        c=e.TEXT_LIGHT,
                        width=1.6,
                        dash="dotted",
                    )
                ],
                t,
            ),
            _ticks([(quantity, "q", "x", TEXT)], t),
            _texts(
                [
                    _text(
                        quantity / 2,
                        0.5,
                        "surplus\nsocial",
                        color=_shade(e.WELFARE, -0.3),
                        size=21,
                        bold=True,
                    )
                ],
                t + 700,
            ),
        ],
        "Quantité (MWh)",
        "€/MWh",
    )


def optimum_option(voll: bool = False, known: bool = True) -> dict:
    """Optimum : le surplus s'accumule jusqu'à q*, puis chaque MWh en plus en retire (perte).

    `known` : courbes déjà vues (slide du surplus social), dessinées sans animation.
    """
    q_opt, v_opt = e.optimum_point(voll)
    end = e._utility_end(voll)
    q, beyond = _q(q_opt), _q(end, q_opt, 60)
    t = 0 if known else 900
    loss = t + 1700
    perte = (
        _text(end + 0.02, 0.12, "perte", ha="left", color=e.ALERT, bold=True)
        if voll
        else _text(0.93, 0.47, "perte", color=e.ALERT, bold=True)
    )
    return _option(
        [
            *_curves(voll, None if known else 0),
            _band(
                q,
                e.marginal_cost(q),
                e.marginal_utility_curve(q, voll),
                _shade(e.WELFARE, 0.75),
                delay=t,
                duration=1500,
            ),
            _texts(
                [
                    _text(
                        0.27,
                        0.52,
                        "surplus\nmaximal",
                        color=_shade(e.WELFARE, -0.3),
                        size=21,
                        bold=True,
                    )
                ],
                t + 900,
            ),
            _guides(
                [segment(q_opt, 0, q_opt, v_opt, c=e.TEXT_LIGHT, width=1.6, dash="dotted")], loss
            ),
            _dot(q_opt, v_opt, loss),
            _ticks([(q_opt, "q*", "x", TEXT)], loss),
            _band(
                beyond,
                e.marginal_utility_curve(beyond, voll),
                e.marginal_cost(beyond),
                _shade(e.ALERT, 0.7),
                delay=loss + 400,
            ),
            _texts([perte], loss + 900),
        ],
        "Quantité (MWh)",
        "€/MWh",
    )


def market_option(voll: bool = False, known: bool = True) -> dict:
    """Équilibre de marché : le prix p* s'affiche, puis partage le surplus en deux.

    `known` : courbes déjà vues, dessinées sans animation.
    """
    q_eq, p_eq = e.optimum_point(voll)
    q = _q(q_eq)
    t = 0 if known else 900
    return _option(
        [
            *_curves(voll, None if known else 0),
            _guides(
                [
                    segment(0, p_eq, q_eq, p_eq, width=1.8, dash="dashed"),
                    segment(q_eq, 0, q_eq, p_eq, c=e.TEXT_LIGHT, width=1.6, dash="dotted"),
                ],
                t,
            ),
            _dot(q_eq, p_eq, t),
            _ticks([(p_eq, "p*", "y", TEXT), (q_eq, "q*", "x", TEXT)], t),
            _band(q, p_eq, e.marginal_utility_curve(q, voll), _shade(e.DEMAND, 0.7), t + 700),
            _texts(
                [
                    _text(
                        0.25 if voll else 0.18,
                        0.63 if voll else 0.56,
                        "surplus des\nconsommateurs",
                        color=_shade(e.DEMAND, -0.35),
                    )
                ],
                t + 1300,
            ),
            _band(q, e.marginal_cost(q), p_eq, _shade(e.SUPPLY, 0.6), t + 1700),
            _texts(
                [_text(0.2, 0.28, "surplus des\nproducteurs", color=_shade(e.SUPPLY, -0.4))],
                t + 2300,
            ),
        ],
        "Quantité (MWh)",
        "€/MWh",
    )
