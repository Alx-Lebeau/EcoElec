"""Socle des graphiques ECharts : bloc HTML, réglages communs, éléments de dessin.

Les options sont des dictionnaires transmis en JSON. Les fonctions JavaScript
(mise en forme des nombres) ne passent pas par le JSON : une chaîne "fn:<nom>"
désigne une fonction de `FORMATTERS` (`pyelec/echarts/echarts.js`).

Éléments de dessin, sur une grille (`grid`, indice des axes x et y) :

- `axis` : axe aux couleurs de la charte ;
- `line` : courbe, avec aire facultative jusqu'à une ordonnée (`area_to`) ;
- `texts` : étiquettes libres (série de points invisibles) ;
- `marks` : points d'un repère (cercle) ;
- `segments` : traits droits, flèches et repères (`markLine`) ;
- `boxes` : rectangles pleins, avec infobulle facultative.
"""

import html
import json

import numpy as np

from pyelec.paths import ROOT

VERSION = "5.6.0"
CDN = f"https://cdn.jsdelivr.net/npm/echarts@{VERSION}"

# Police et couleurs de la charte (commun/charte.scss : $police, $clair-texte,
# $clair-texte-discret, $gris-filet, $bleu)
FONT = '"Source Sans 3", "Helvetica Neue", Helvetica, Arial, sans-serif'
TEXT = "#1c2230"
TEXT_LIGHT = "#5d6573"
GRID_LINE = "#e3e6eb"
AXIS_LINE = "#cbd5e1"
ACCENT = "#1f3a68"
NBSP = " "  # avant : ; ! ?
NNBSP = " "  # avant %, dans les nombres

# Tailles de texte (px à 1280 × 720)
SIZE = 19  # étiquettes
SIZE_AXIS = 17  # graduations, noms d'axes


def fr(value: float, digits: int = 0) -> str:
    """Nombre au format français (virgule décimale, espace fine des milliers)."""
    return f"{value:,.{digits}f}".replace(",", NNBSP).replace(".", ",").replace("-", "−")


def _typography(node):
    """Espaces insécables des textes du graphique (comme `typographie.lua`).

    Convertit aussi les nombres numpy et arrondit les décimales (poids du JSON).
    """
    if isinstance(node, dict):
        return {k: _typography(v) for k, v in node.items()}
    if isinstance(node, list | tuple):
        return [_typography(v) for v in node]
    if isinstance(node, np.bool_):
        return bool(node)
    if isinstance(node, np.integer):
        return int(node)
    if isinstance(node, float | np.floating):
        return round(float(node), 3)
    if isinstance(node, str) and not node.startswith("fn:"):
        for mark in ":;!?":
            node = node.replace(f" {mark}", f"{NBSP}{mark}")
        return node.replace(" %", f"{NNBSP}%")
    return node


def loader_html() -> str:
    """Bibliothèque ECharts, langue française et initialisation dans reveal.js."""
    script = (ROOT / "pyelec" / "echarts" / "echarts.js").read_text(encoding="utf-8")
    return (
        f'<script src="{CDN}/dist/echarts.min.js"></script>\n'
        f'<script src="{CDN}/i18n/langFR.js"></script>\n'
        f"<script>\n{script}</script>\n"
    )


def source_html(source: str, date: str | None = None) -> str:
    """Mention « Source : …, date » sous une figure."""
    text = f"Source{NBSP}: {source}" + (f", {date}" if date else "")
    return f'<p class="source-figure">{html.escape(text)}</p>'


def chart(
    option: dict | list[dict],
    height: int = 420,
    source: str | None = None,
    date: str | None = None,
    first_fragment: int = 1,
) -> str:
    """Bloc HTML brut d'un graphique (à imprimer dans une cellule `output: asis`).

    `height` : hauteur en pixels de la slide (1280 × 720). `source`, `date` :
    mention « Source : …, date » sous le graphique (règle du cours).

    `option` : une liste pour un graphique par étapes, une option par étape. La première
    s'affiche avec la slide, les suivantes avec les fragments d'index `first_fragment`, puis +1
    (textes de la slide compris). Un `id` commun à deux étapes : la série se transforme.
    """
    fragments = "".join(
        f'<span class="fragment etape-echart" data-fragment-index="{first_fragment + k}"></span>'
        for k in range(len(option) - 1 if isinstance(option, list) else 0)
    )
    option = _typography(option)
    parts = ["```{=html}"]
    data = json.dumps(option, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("</", "<\\/")  # pas de fin de balise dans le script
    parts.append(
        f'<div class="echart"><div class="echart-canvas" style="height:{height}px"></div>'
        f'<script type="application/json">{data}</script>{fragments}</div>'
    )
    if source:
        parts.append(source_html(source, date))
    parts.append("```")
    return "\n".join(parts)


def _base(**option) -> dict:
    """Réglages communs : police, couleurs du texte, infobulles."""
    return {
        "textStyle": {"fontFamily": FONT, "color": TEXT, "fontSize": 20},
        "animationDuration": 700,
        "animationDurationUpdate": 500,
        "tooltip": {
            "textStyle": {"fontFamily": FONT, "fontSize": 17, "color": TEXT},
            "borderColor": AXIS_LINE,
        },
        **option,
    }


def _title(text: str, left, top, size: int = 22) -> dict:
    return {
        "text": text,
        "left": left,
        "top": top,
        "textStyle": {"fontFamily": FONT, "fontSize": size, "fontWeight": "bold", "color": TEXT},
    }


def tooltip(trigger: str = "item", **extra) -> dict:
    """Infobulle : `item` (une donnée, champ `tip` préparé en Python) ou `axis`."""
    base = {
        "trigger": trigger,
        "textStyle": {"fontFamily": FONT, "fontSize": 17, "color": TEXT},
        "borderColor": AXIS_LINE,
    }
    if trigger == "item":
        base["formatter"] = "fn:tip"
    return {**base, **extra}


# ---------------------------------------------------------------------------
# Axes


def axis(
    kind: str = "value",
    grid: int = 0,
    name: str | None = None,
    labels: bool = True,
    split: bool = True,
    formatter: str | None = None,
    name_gap: int = 30,
    **extra,
) -> dict:
    """Axe aux couleurs de la charte. `name` : nom centré le long de l'axe."""
    a = {
        "type": kind,
        "gridIndex": grid,
        "axisLine": {"show": True, "lineStyle": {"color": TEXT_LIGHT}},
        "axisTick": {"show": False},
        "axisLabel": {"show": labels, "color": TEXT_LIGHT, "fontSize": SIZE_AXIS},
        "splitLine": {"show": split, "lineStyle": {"color": GRID_LINE}},
    }
    if formatter:
        a["axisLabel"]["formatter"] = formatter
    if name:
        a.update(
            name=name,
            nameLocation="middle",
            nameGap=name_gap,
            nameTextStyle={"color": TEXT, "fontSize": SIZE_AXIS},
        )
    if kind == "value" and extra.get("max") is not None:
        # Maximum calculé (marge au-dessus des données) : pas de graduation à cette valeur
        a["axisLabel"]["showMaxLabel"] = False
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(a.get(key), dict):
            a[key] = {**a[key], **value}
        else:
            a[key] = value
    return a


def hours_axis(grid: int = 0, name: str | None = None, **extra) -> dict:
    """Axe des heures de l'année (0 à 8 760, graduations tous les 2 000)."""
    return axis(
        "value",
        grid,
        name,
        min=0,
        max=8760,
        interval=2000,
        split=False,
        formatter="fn:milliers",
        **extra,
    )


# ---------------------------------------------------------------------------
# Séries


def _on(grid: int) -> dict:
    return {"xAxisIndex": grid, "yAxisIndex": grid}


def line(
    data,
    c: str,
    width: float = 3,
    name: str | None = None,
    grid: int = 0,
    dash=None,
    area_to: float | None = None,
    area_color: str | None = None,
    area_opacity: float = 1.0,
    step: str | bool = False,
    opacity: float = 1.0,
    z: int = 2,
    tooltip: bool | str = False,
    end_label: str | None = None,
    **extra,
) -> dict:
    """Courbe (`data` : liste de [x, y]). `area_to` : aire jusqu'à cette ordonnée.

    `tooltip` : la courbe figure dans l'infobulle d'axe. Une chaîne "fn:<nom>" met
    en forme ses valeurs.
    """
    s = {
        "type": "line",
        **_on(grid),
        "data": data,
        "showSymbol": False,
        "symbol": "none",
        "step": step,
        "z": z,
        "lineStyle": {"color": c, "width": width, "opacity": opacity},
        "itemStyle": {"color": c},
        "emphasis": {"disabled": True},
        "silent": not tooltip,
        "tooltip": {"show": bool(tooltip)},
    }
    if isinstance(tooltip, str):
        s["tooltip"]["valueFormatter"] = tooltip
    if name:
        s["name"] = name
    if dash:
        s["lineStyle"]["type"] = dash
    if width == 0:
        s["lineStyle"]["opacity"] = 0
    if area_to is not None:
        s["areaStyle"] = {
            "origin": area_to,
            "color": area_color or c,
            "opacity": area_opacity,
        }
    if end_label:
        s["endLabel"] = {
            "show": True,
            "formatter": end_label,
            "color": c,
            "fontSize": SIZE,
            "fontWeight": "bold",
            "distance": 6,
        }
    s.update(extra)
    return s


def texts(items: list[dict], grid: int = 0, z: int = 10) -> dict:
    """Étiquettes libres. Chaque élément : `x`, `y`, `text`, et facultatifs `color`,
    `size`, `bold`, `pos` (position ECharts autour du point : top, bottom, left,
    right, inside), `align`, `valign`, `offset` ([dx, dy] en px), `bg` (fond), `rich`
    (styles des passages « {nom|texte} »)."""
    data = []
    for it in items:
        lab = {
            "show": True,
            "formatter": it["text"],
            "position": it.get("pos", "inside"),
            "color": it.get("color", TEXT),
            "fontSize": it.get("size", SIZE),
            "fontWeight": "bold" if it.get("bold", True) else "normal",
            "lineHeight": round(it.get("size", SIZE) * 1.2),
            "distance": it.get("distance", 6),
        }
        for key, name in (("align", "align"), ("valign", "verticalAlign"), ("offset", "offset")):
            if key in it:
                lab[name] = it[key]
        if "rich" in it:
            lab["rich"] = it["rich"]
        if "bg" in it:
            lab.update(backgroundColor=it["bg"], padding=[1, 3])
        data.append({"value": [it["x"], it["y"]], "label": lab})
    return {
        "type": "scatter",
        **_on(grid),
        "symbolSize": 0,
        "silent": True,
        "clip": False,  # étiquettes dans les marges (bout des courbes)
        "z": z,
        "tooltip": {"show": False},
        "emphasis": {"disabled": True},
        "data": data,
    }


def marks(
    points,
    c: str = TEXT,
    size=11,
    hollow: bool = False,
    grid: int = 0,
    tips=None,
    symbol: str = "circle",
):
    """Points repères (`points` : liste de [x, y]). `tips` : infobulles, une par point."""
    data = [{"value": list(p), **({"tip": tips[i]} if tips else {})} for i, p in enumerate(points)]
    return {
        "type": "scatter",
        **_on(grid),
        "symbol": symbol,
        "symbolSize": size,
        "clip": False,
        "z": 9,
        "silent": tips is None,
        "tooltip": {"show": tips is not None},
        "itemStyle": (
            {"color": "#fff", "borderColor": c, "borderWidth": 2.5} if hollow else {"color": c}
        ),
        "data": data,
    }


def segment(
    x0,
    y0,
    x1,
    y1,
    c: str = TEXT,
    width: float = 1.5,
    dash=None,
    arrow: str | None = None,
    text: str | None = None,
    text_pos: str = "middle",
    size: int = SIZE,
    bold: bool = True,
) -> list[dict]:
    """Trait de (x0, y0) à (x1, y1), pour `segments`. `arrow` : « fin », « début »
    ou « deux » (pointes de flèche)."""
    heads = {
        None: ("none", "none"),
        "fin": ("none", "arrow"),
        "début": ("arrow", "none"),
        "deux": ("arrow", "arrow"),
    }[arrow]
    style = {"color": c, "width": width, "type": dash or "solid"}
    label = {"show": False}
    if text:
        label = {
            "show": True,
            "formatter": text,
            "position": text_pos,
            "color": c,
            "fontSize": size,
            "fontWeight": "bold" if bold else "normal",
        }
    return [
        {"coord": [x0, y0], "symbol": heads[0], "lineStyle": style, "label": label},
        {"coord": [x1, y1], "symbol": heads[1]},
    ]


def segments(items: list, grid: int = 0, z: int = 6) -> dict:
    """Traits droits et flèches (`items` : résultats de `segment`)."""
    return {
        "type": "line",
        **_on(grid),
        "data": [],
        "silent": True,
        "z": z,
        "markLine": {
            "silent": True,
            "animation": False,
            "symbolSize": 11,
            "precision": 4,
            "data": items,
        },
    }


def box(x0, x1, y0, y1, c: str, opacity: float = 1.0, tip: str | None = None) -> dict:
    """Rectangle plein de (x0, y0) à (x1, y1), pour `boxes`. `tip` : infobulle."""
    item = {"value": [x0, x1, y0, y1], "itemStyle": {"color": c, "opacity": opacity}}
    if tip:
        item["tip"] = tip
    return item


def boxes(items: list, grid: int = 0, z: int = 1, enter: str | None = None) -> dict:
    """Rectangles pleins (`items` : résultats de `box`), dessinés par `fn:rectangle`.

    Infobulle au survol des rectangles qui ont un `tip`. `enter` : entrée animée,
    « monte » (depuis la base du rectangle) ou « fondu ».
    """
    return {
        "type": "custom",
        **_on(grid),
        "renderItem": f"fn:rectangle-{enter}" if enter else "fn:rectangle",
        "encode": {"x": [0, 1], "y": [2, 3]},
        "z": z,
        "silent": not any("tip" in it for it in items),
        "emphasis": {"disabled": True},
        "data": items,
    }


def hatch(x0, x1, y0, y1, fill: str, lines: str, opacity: float = 1.0) -> dict:
    """Rectangle hachuré de (x0, y0) à (x1, y1), pour `hatches` : fond `fill`, traits `lines`."""
    return {
        "value": [x0, x1, y0, y1],
        "itemStyle": {"color": fill, "opacity": opacity, "borderColor": lines},
    }


def hatches(items: list, grid: int = 0, z: int = 2) -> dict:
    """Rectangles hachurés (`items` : résultats de `hatch`), dessinés par `fn:hachures`."""
    return {**boxes(items, grid, z), "renderItem": "fn:hachures", "silent": True}


def legend(names: list[str], **extra) -> dict:
    """Légende horizontale en haut du graphique."""
    style = {
        "data": names,
        "top": 0,
        "left": "center",
        "itemWidth": 22,
        "itemHeight": 12,
        "itemGap": 18,
        "selectedMode": False,
        "textStyle": {"fontSize": SIZE_AXIS, "color": TEXT},
        **extra,
    }
    return {k: v for k, v in style.items() if v is not None}  # None : position retirée


# ---------------------------------------------------------------------------
# Mise en scène : un graphique qui se construit dans l'ordre du raisonnement


def timing(delay: int | None, duration: int = 800) -> dict:
    """Animation d'entrée d'une série : début `delay` (ms) ; None, dessinée d'emblée."""
    if delay is None:
        return {"animation": False}
    return {
        "animation": True,  # `segments` coupe l'animation de ses traits par défaut
        "animationDelay": delay,
        "animationDuration": duration,
        "animationEasing": "cubicOut",
    }


def animate(series: dict, delay: int | None, duration: int = 800) -> dict:
    """Règle l'entrée d'une série (traits de `segments` compris) ; renvoie la série."""
    target = series.get("markLine", series)
    target.update(timing(delay, duration))
    return series


def stage(phases: list, play=True) -> list[dict]:
    """Séries d'un graphique, phase par phase.

    `phases` : (nom, groupes, pas) ; un groupe est une liste de séries qui entrent
    ensemble, les groupes d'une phase se suivent à `pas` ms d'écart (paliers l'un
    après l'autre), la phase suivante commence ensuite. `play` : noms des phases à
    animer (True : toutes). Les autres phases sont dessinées d'emblée : ce qu'une
    slide précédente montrait déjà ne se rejoue pas. Sans animation à l'impression.
    """
    out, t = [], 0
    for name, groups, step in phases:
        on = play is True or name in play
        for i, group in enumerate(groups):
            for s in group:
                out.append(animate(s, t + i * step if on else None))
        if on and groups:
            t += (len(groups) - 1) * step + 800
    return out
