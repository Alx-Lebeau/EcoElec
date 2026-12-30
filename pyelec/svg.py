"""Schémas matplotlib intégrés aux slides : SVG dans la page, dessiné par étapes.

Usage dans un `slides.qmd`, cellule `#| output: asis` :

    from pyelec import svg
    fig, ax = new_figure()
    grid_diagram(ax, labels=True)
    print(svg.inline(fig, "Schéma du système électrique"))

Le SVG est écrit dans la page, pas dans un fichier image : son texte est du vrai texte,
à la police du deck, net à toute taille, et ses éléments s'animent en CSS
(`.schema-svg`, `commun/slides.scss`).

Deux animations, jouées à l'arrivée sur la slide et absentes des PDF :

- étapes : les éléments dessinés sous `with step(ax, n)`, ou passés à `reveal`, entrent
  en fondu à l'étape n.
  Les éléments hors étape sont là d'emblée.
  Avec `first_fragment`, elles se révèlent au clic (fragments de reveal.js) ;
- recoloration : `before`, le même schéma avec d'autres couleurs. Les éléments dont la
  couleur diffère partent de celle de `before`.
"""

import hashlib
import html
import io
import re
from contextlib import contextmanager

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib import font_manager

from pyelec.paths import ROOT

# Police des slides (commun/charte.scss : $police), en TTF statiques : matplotlib ne lit
# ni le WOFF2 ni les axes d'une police variable (commun/README.md, Polices). Elle sert à
# mesurer les textes, la page les affiche avec sa propre version de la police.
FONTS = ("source-sans-3-regular.ttf", "source-sans-3-gras.ttf")
FAMILY = "Source Sans 3"

_STEP = "etape-"


def reveal(artists, n: int) -> None:
    """Les éléments `artists` entrent à l'étape `n` (1, 2…)."""
    for artist in artists:
        artist.set_gid(f"{_STEP}{n}")
        arrow = getattr(artist, "arrow_patch", None)  # flèche d'une annotation
        if arrow is not None:
            arrow.set_gid(f"{_STEP}{n}")


@contextmanager
def step(ax: plt.Axes, n: int):
    """Les éléments ajoutés à `ax` dans ce bloc entrent à l'étape `n` (1, 2…)."""
    known = set(ax.get_children())
    yield
    reveal([a for a in ax.get_children() if a not in known], n)


def _render(fig: plt.Figure) -> str:
    """Balise <svg> de la figure, sans en-tête XML ni métadonnées, texte non vectorisé."""
    for name in FONTS:
        path = ROOT / "commun" / "polices" / name
        if not any(f.fname == str(path) for f in font_manager.fontManager.ttflist):
            font_manager.fontManager.addfont(path)
    buffer = io.StringIO()
    rc = {"svg.fonttype": "none", "svg.hashsalt": "ecoelec", "font.family": FAMILY}
    with mpl.rc_context(rc):
        for text in fig.findobj(mpl.text.Text):
            text.set_fontfamily(FAMILY)
        fig.savefig(buffer, format="svg", bbox_inches="tight", pad_inches=0.02, transparent=True)
    plt.close(fig)
    out = buffer.getvalue()
    out = out[out.index("<svg") :]
    out = re.sub(r"\s*<metadata>.*?</metadata>", "", out, flags=re.DOTALL)
    # Règle « * { … } » de matplotlib : dans la page, elle vaudrait pour tout le deck.
    # Reportée sur la balise <svg>, dont les éléments héritent (voir `inline`).
    return re.sub(r"<style[^>]*>.*?</style>", "", out, flags=re.DOTALL)


_STYLE = re.compile(r'style="([^"]*)"')


def _recolor(after: str, before: str) -> str:
    """Marque les éléments de `after` dont le remplissage ou le trait diffère de `before`."""
    old = _STYLE.findall(before)
    if len(old) != len(_STYLE.findall(after)):
        raise ValueError("recoloration : les deux schémas n'ont pas les mêmes éléments")
    styles = iter(old)

    def mark(match: re.Match) -> str:
        previous, current = next(styles), match.group(1)
        if previous == current:
            return match.group(0)
        # Valeurs par défaut du SVG, que matplotlib n'écrit pas
        colors = {"fill": "#000000", "stroke": "none"}
        colors.update(re.findall(r"(?<![-\w])(fill|stroke): (#\w+|none)", previous))
        start = "".join(f"; --de-{k}: {v}" for k, v in colors.items())
        return f'class="recolore" style="{current}{start}"'

    return _STYLE.sub(mark, after)


def inline(
    fig: plt.Figure,
    alt: str,
    classes: str = "",
    before: plt.Figure | None = None,
    source: str | None = None,
    date: str | None = None,
    first_fragment: int | None = None,
) -> str:
    """Bloc HTML brut du schéma (à imprimer dans une cellule `output: asis`).

    `alt` : description, lue par les lecteurs d'écran. `classes` : classes de mise en
    page (`schema-focus`, `figure-colonne`). `before` : schéma de mêmes éléments dont
    partent les couleurs. `source`, `date` : mention sous le schéma, s'il montre des
    données. `first_fragment` : étapes révélées au clic plutôt qu'à l'arrivée sur la slide,
    l'étape 1 au fragment de cet index, puis +1. Les figures sont fermées.
    """
    out = _render(fig)
    if before is not None:
        out = _recolor(out, _render(before))

    def stage(match: re.Match) -> str:
        n = int(match.group(1))
        if first_fragment is None:
            return f'class="etape-svg" style="--etape: {n}"'
        return f'class="fragment" data-fragment-index="{first_fragment + n - 1}"'

    out = re.sub(rf'id="{_STEP}(\d+)"', stage, out)
    # Identifiants propres au schéma : plusieurs SVG partagent la même page.
    prefix = "s" + hashlib.sha256((out + alt).encode()).hexdigest()[:8]
    out = re.sub(r'\bid="([^"]+)"', rf'id="{prefix}-\1"', out)
    out = re.sub(r"url\(#([^)]+)\)", rf"url(#{prefix}-\1)", out)
    out = re.sub(r'href="#([^"]+)"', rf'href="#{prefix}-\1"', out)
    # Dimensions fixées par la mise en page, proportions par `viewBox`.
    head, body = out.split(">", 1)
    head = re.sub(r'\s(width|height)="[^"]*"', "", head)
    head += ' style="stroke-linejoin: round; stroke-linecap: butt"'
    head += f' role="img" aria-label="{html.escape(alt)}"'
    names = " ".join(["schema-svg", *classes.split()])
    block = f'<div class="{names}">{head}>{body.strip()}</div>'
    if source:
        from pyelec.echarts.core import source_html  # import tardif : évite un cycle

        block += "\n" + source_html(source, date)
    return f"```{{=html}}\n{block}\n```"
