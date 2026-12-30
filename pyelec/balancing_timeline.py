"""Frises de l'équilibrage, de la veille à la livraison : séquence réelle, puis stylisée.

Les échéances viennent de `data/exploitation/echeances-equilibrage.csv` (sources dans
`data/README.md`). Exemple suivi : le quart d'heure livré à 14 h.

- `load_deadlines` : échéances, en heures par rapport au début de la livraison ;
- `spot_to_real_time` : le spot la veille, la livraison en temps réel ;
- `sequence` : de la veille au matin au règlement des écarts, une ligne par produit ;
- `operational_window` : zoom sur la dernière heure, quand le gestionnaire de réseau agit ;
- `stylised_sequence` : séquence simplifiée, utilisée dans la suite du cours et dans le TP.

Sur les slides (`pyelec.svg.inline`), chaque frise se construit ligne par ligne.
"""

from contextlib import nullcontext

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyBboxPatch

from pyelec.dispatch import DEMAND
from pyelec.paths import DATA_DIR
from pyelec.schema import ACCENTS, TEXT, TEXT_LIGHT, _shade
from pyelec.svg import step

# Début de la livraison suivie (heure du jour J) et durée (heures).
DELIVERY = 14
QUARTER = 0.25

ACTORS = DEMAND  # échanges entre acteurs
CAPACITY = ACCENTS["production"]  # capacité réservée par le gestionnaire de réseau
ENERGY = ACCENTS["distribution"]  # énergie activée par le gestionnaire de réseau
SCHEDULES = TEXT_LIGHT  # déclarations, sans échange
ALERT = "#dc2626"  # aléas


def load_deadlines() -> pd.Series:
    """Échéances (heures avant la livraison, négatives), indexées par identifiant."""
    raw = pd.read_csv(DATA_DIR / "exploitation" / "echeances-equilibrage.csv", index_col=0)
    clock = raw["heure"].str.split(":", expand=True).astype(float)
    fixed = raw["jour"] * 24 + clock[0] + clock[1] / 60 - DELIVERY
    return fixed.fillna(-raw["avant_livraison_min"] / 60).rename("heures")


def clock_label(hours: float) -> str:
    """Heure de la journée (« 13 h 35 ») d'un instant compté depuis la livraison."""
    minutes = round((DELIVERY + hours) % 24 * 60)
    h, m = divmod(minutes, 60)
    if not m:
        return f"{h} h"
    return f"{h} h {m:02d}"


def _lane(ax, y, name, c):
    ax.text(-0.012, y, name, transform=ax.get_yaxis_transform(), ha="right", va="center",
            color=_shade(c, -0.3), fontsize=12.5, fontweight="bold", linespacing=1.05)  # fmt: skip


def _bar(ax, x0, x1, y, c, text="", height=0.46):
    ax.add_patch(FancyBboxPatch((x0, y - height / 2), x1 - x0, height, fc=_shade(c, 0.78), ec=c,
                                lw=1.3, zorder=2,
                                boxstyle="round,pad=0,rounding_size=0"))  # fmt: skip
    if text:
        ax.text((x0 + x1) / 2, y, text, ha="center", va="center", color=_shade(c, -0.4),
                fontsize=11.5, zorder=4)  # fmt: skip


def _event(ax, x, y, c, text, side="right", gap=7):
    ax.plot(x, y, "D", color=c, ms=8, zorder=5, mec="white", mew=1)
    offset, ha = {"right": ((gap, 0), "left"), "left": ((-gap, 0), "right"),
                  "top": ((0, gap), "center")}[side]  # fmt: skip
    ax.annotate(text, (x, y), xytext=offset, textcoords="offset points", ha=ha,
                va="bottom" if side == "top" else "center", color=TEXT, fontsize=11,
                linespacing=1.05, zorder=6)  # fmt: skip


def _frame(ax, x0, x1, lanes):
    ax.set_xlim(x0, x1)
    ax.set_ylim(-0.55, lanes - 0.35)
    ax.grid(False)
    ax.set_yticks([])
    for side in ("left", "right", "top"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(TEXT_LIGHT)
    ax.tick_params(axis="x", colors=TEXT_LIGHT, labelsize=11)


def spot_to_real_time(ax: plt.Axes, deadlines: pd.Series) -> None:
    """Du marché spot, la veille à midi, à la livraison, tout au long du jour J (axe en
    heures depuis minuit)."""
    spot = deadlines["spot"] + DELIVERY
    ax.set_xlim(-18, 25)
    ax.set_ylim(-0.75, 1.45)
    ax.axis("off")
    ax.annotate("", (25, 0), (-18, 0), zorder=1,
                arrowprops={"arrowstyle": "-|>", "color": TEXT_LIGHT, "lw": 1.3,
                            "shrinkA": 0, "shrinkB": 0})  # fmt: skip
    ax.plot([0, 0], [-0.3, 1.4], color=TEXT_LIGHT, lw=1, ls=(0, (2, 3)), zorder=1)
    for x, day in (((spot * 1.5) / 2, "la veille (J-1)"), (12, "le jour J")):
        ax.text(x, 1.3, day, ha="center", va="center", color=TEXT_LIGHT, fontsize=12.5)
    with step(ax, 1):
        ax.plot(spot, 0, "D", color=ACTORS, ms=12, mec="white", mew=1, zorder=5)
        ax.text(spot, 0.32, "marché spot", ha="center", va="bottom", fontsize=14.5,
                fontweight="bold", color=_shade(ACTORS, -0.3))  # fmt: skip
        ax.text(spot, -0.3, f"enchère de {clock_label(deadlines['spot'])},\nsur des prévisions",
                ha="center", va="top", color=TEXT, fontsize=12, linespacing=1.05)  # fmt: skip
    with step(ax, 2):
        ax.annotate("", (-0.3, 0.55), (spot + 4.6, 0.55),
                    arrowprops={"arrowstyle": "-|>", "color": ALERT, "lw": 1.8,
                                "shrinkA": 0, "shrinkB": 0})  # fmt: skip
        ax.text((spot + 4.3) / 2, 0.65, "aléas", ha="center", va="bottom", color=ALERT,
                fontsize=12.5, fontweight="bold")  # fmt: skip
    with step(ax, 3):
        _bar(ax, 0, 24, 0, ENERGY, height=0.4)
        ax.text(12, 0.32, "temps réel", ha="center", va="bottom", fontsize=14.5,
                fontweight="bold", color=_shade(ENERGY, -0.3))  # fmt: skip
        ax.text(12, -0.3, "livraison, équilibre à chaque instant", ha="center", va="top",
                color=TEXT, fontsize=12)  # fmt: skip


def sequence(ax: plt.Axes, deadlines: pd.Series) -> None:
    """De la veille, 7 h, à la livraison du jour J : qui échange quoi, et quand."""
    d = deadlines
    end = 4.5
    _frame(ax, -24 + 7 - DELIVERY, end, 5)
    midnight = -DELIVERY
    ax.axvline(midnight, color=TEXT_LIGHT, lw=1, ls=(0, (2, 3)), zorder=1)
    for x, day, ha in ((midnight - 0.3, "la veille (J-1)", "right"),
                       (midnight + 0.3, "le jour J", "left")):  # fmt: skip
        ax.text(x, 4.62, day, ha=ha, va="top", color=TEXT_LIGHT, fontsize=11.5)

    y = 4
    _lane(ax, y, "Réserves :\ncapacité", CAPACITY)
    with step(ax, 1):
        auctions = [d[f"capacite-{name}"] for name in ("fcr", "afrr", "mfrr")]
        ax.plot(auctions[:2], [y, y], "D", color=CAPACITY, ms=8, mec="white", mew=1, zorder=5)
        first, second, third = (clock_label(x) for x in auctions)
        _event(ax, auctions[2], y, CAPACITY,
               f"appels d'offres de RTE pour le jour J :\nFCR {first}, aFRR {second}, mFRR {third}")  # fmt: skip

    y = 3
    _lane(ax, y, "Spot", ACTORS)
    with step(ax, 2):
        _event(
            ax,
            d["spot"],
            y,
            ACTORS,
            f"enchère de {clock_label(d['spot'])}, un prix\npar quart d'heure du jour J",
        )

    y = 2
    _lane(ax, y, "Infrajournalier", ACTORS)
    with step(ax, 3):
        _bar(ax, d["infrajournalier-continu"], 0, y, ACTORS)
        ax.text((d["infrajournalier-enchere-2"] + d["infrajournalier-enchere-3"]) / 2, y,
                "échanges en continu", ha="center", va="center", color=_shade(ACTORS, -0.4),
                fontsize=11.5, zorder=4)  # fmt: skip
        for k in (1, 2, 3):
            x = d[f"infrajournalier-enchere-{k}"]
            _event(ax, x, y, ACTORS, f"enchère {clock_label(x)}", "top", 13)

    y = 1
    _lane(ax, y, "Programmes\ndéclarés à RTE", SCHEDULES)
    with step(ax, 4):
        _bar(ax, d["programmes"], d["programme-fige"], y, SCHEDULES, "mises à jour")
        _event(ax, d["programmes"], y, SCHEDULES, f"première version\n{clock_label(d['programmes'])}",
               "left", 9)  # fmt: skip

    y = 0
    _lane(ax, y, "Équilibrage :\nénergie", ENERGY)
    with step(ax, 5):
        start = d["programme-fige"]
        _bar(ax, start, QUARTER, y, ENERGY)
        ax.text(start - 0.3, y, "fenêtre opérationnelle", ha="right", va="center",
                color=_shade(ENERGY, -0.3), fontsize=11.5, fontweight="bold")  # fmt: skip
        ax.text(QUARTER + 0.3, y, "puis règlement\ndes écarts", ha="left", va="center", color=TEXT,
                fontsize=11, linespacing=1.05)  # fmt: skip

    ax.axvline(0, color=TEXT, lw=1.8, zorder=3)
    ax.text(0.3, 3.5, f"temps réel :\nlivraison\nde {clock_label(0)}", ha="left", va="center", color=TEXT,
            fontsize=12, fontweight="bold", linespacing=1.05)  # fmt: skip
    ticks = [h - DELIVERY for h in range(-16, 17, 4)]
    ax.set_xticks(ticks, [clock_label(t) for t in ticks])


def operational_window(ax: plt.Axes, deadlines: pd.Series) -> None:
    """Zoom sur la dernière heure avant la livraison (axe en minutes)."""
    d = deadlines * 60
    stop = QUARTER * 60
    _frame(ax, -88, 38, 5)
    ax.axvspan(d["programme-fige"], stop, color=_shade(ENERGY, 0.9), lw=0, zorder=0)
    ax.text((d["programme-fige"] + stop) / 2, 4.6,
            f"fenêtre opérationnelle : {clock_label((stop - d['programme-fige']) / 60 - DELIVERY)}",
            ha="center", va="top", color=_shade(ENERGY, -0.3), fontsize=12,
            fontweight="bold")  # fmt: skip
    ax.axvspan(0, stop, color=_shade(ENERGY, 0.7), lw=0, zorder=0.5)

    y = 3.75
    _lane(ax, y, "Échanges\nentre acteurs", ACTORS)
    with step(ax, 1):
        _bar(ax, -88, d["infrajournalier-frontieres"], y, ACTORS, "avec l'étranger")
        _bar(ax, d["infrajournalier-frontieres"], 0, y, ACTORS, "en France seulement")

    y = 2.8
    _lane(ax, y, "Programmes\ndéclarés à RTE", SCHEDULES)
    with step(ax, 2):
        _bar(ax, -88, d["programme-fige"], y, SCHEDULES, "modifiables")
        ax.text(d["programme-fige"] + 2, y, "figés : RTE prend la main", ha="left",
                va="center", color=TEXT, fontsize=11.5)  # fmt: skip

    y = 1.85
    _lane(ax, y, "Offres d'énergie\naFRR et mFRR", ENERGY)
    with step(ax, 3):
        _bar(ax, -88, d["offres-energie"], y, ENERGY, "dépôt et modification par les acteurs")
        _event(
            ax, d["offres-energie"], y, ENERGY, f"clôture\n{clock_label(d['offres-energie'] / 60)}"
        )

    y = 0.9
    _lane(ax, y, "Activation mFRR", ENERGY)
    with step(ax, 4):
        _event(ax, d["demande-mari"], y, ENERGY,
               f"demande de RTE à la plateforme\neuropéenne, {clock_label(d['demande-mari'] / 60)}",
               "left", 9)  # fmt: skip
        # Forme du produit standard : rampe de 10 min centrée sur le début et la fin
        ramp = [-5, 5, stop - 5, stop + 5]
        ax.fill_between(ramp, y - 0.23, [y - 0.23, y + 0.23, y + 0.23, y - 0.23],
                        color=ENERGY, alpha=0.75, lw=0, zorder=3)  # fmt: skip
        ax.text(stop + 7, y, "puissance\nlivrée", ha="left", va="center", color=TEXT, fontsize=11,
                linespacing=1.05)  # fmt: skip

    y = 0
    _lane(ax, y, "FCR et aFRR", ENERGY)
    with step(ax, 5):
        _bar(ax, -88, 38, y, ENERGY, "réglage automatique, à chaque instant")

    ax.text(stop / 2, -0.4, "livraison", ha="center", va="center", color=TEXT, fontsize=11.5,
            fontweight="bold")  # fmt: skip
    ticks = [-75, -60, -45, -30, -15, 0, 15, 30]
    ax.set_xticks(ticks, [clock_label(t / 60) for t in ticks])


def _phase(ax, x0, x1, y, c, title, detail, faded=False):
    """Étape : nom du produit en gras, précision dessous."""
    text = TEXT
    if faded:
        c, text = "#cbd5e1", "#b0bac8"
    _bar(ax, x0, x1, y, c, height=0.72)
    middle = (x0 + x1) / 2
    ax.text(middle, y + 0.15, title, ha="center", va="center", color=text if faded else _shade(c, -0.4),
            fontsize=13, fontweight="bold", zorder=4)  # fmt: skip
    ax.text(middle, y - 0.16, detail, ha="center", va="center", color=text, fontsize=11.5,
            zorder=4)  # fmt: skip


def stylised_sequence(ax: plt.Axes, highlight: set[str] | None = None) -> None:
    """Séquence simplifiée du cours : mêmes lignes et couleurs que `sequence`, sans échelle
    de temps. `highlight` : étapes mises en avant (`capacite`, `activation`, `spot`,
    `ajustement`, `ecarts`), les autres estompées. Par défaut, toutes, dans l'ordre du temps
    (étapes). Avec `highlight`, la frise est déjà connue : pas d'étapes."""

    def phase(key, *args):
        _phase(ax, *args, faded=highlight is not None and key not in highlight)

    def stage(n):
        return step(ax, n) if highlight is None else nullcontext()

    _frame(ax, 0, 13, 4)
    ax.set_ylim(-0.5, 4.1)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    eve, shock, live, after = (0, 5.4), (5.4, 6.8), (6.8, 10.9), (10.9, 13)

    ax.axvspan(*shock, color=_shade(TEXT_LIGHT, 0.88), lw=0, zorder=0)
    ax.axvspan(*live, color=_shade(ENERGY, 0.9), lw=0, zorder=0)
    for (x0, x1), name in ((eve, "La veille"), (shock, "Aléas"), (live, "Temps réel"),
                           (after, "Après")):  # fmt: skip
        ax.text((x0 + x1) / 2, 3.85, name, ha="center", va="center", color=TEXT, fontsize=13,
                fontweight="bold")  # fmt: skip
    with stage(3):
        ax.text(sum(shock) / 2, 1.5, "erreurs de\nprévision,\npannes", ha="center", va="center",
                color=ALERT, fontsize=11.5, fontweight="bold", linespacing=1.15)  # fmt: skip

    y = 3
    _lane(ax, y, "Réserve\nautomatique", CAPACITY)
    with stage(1):
        phase("capacite", 0.1, 2.6, y, CAPACITY, "capacité", "achetée par le GRT")
    with stage(4):
        phase("activation", 6.95, 9.1, y, ENERGY, "énergie", "erreurs rapides")
        ax.annotate("", (6.9, y), (2.65, y), zorder=3,
                    arrowprops={"arrowstyle": "-|>", "color": CAPACITY, "lw": 1.5, "ls": "--",
                                "shrinkA": 0, "shrinkB": 0})  # fmt: skip
        ax.text(4, y + 0.12, "reste disponible", ha="center", va="bottom", color=TEXT,
                fontsize=11.5)  # fmt: skip

    y = 2
    _lane(ax, y, "Spot", ACTORS)
    with stage(2):
        phase("spot", 2.8, 5.3, y, ACTORS, "énergie", "équilibre prévu")

    y = 1
    _lane(ax, y, "Ajustement", ENERGY)
    with stage(5):
        phase("ajustement", 8.65, 10.8, y, ENERGY, "énergie", "erreurs durables")

    y = 0
    _lane(ax, y, "Écarts", SCHEDULES)
    with stage(6):
        phase("ecarts", 11, 12.95, y, SCHEDULES, "règlement", "prix des écarts")
    ax.annotate("", (13, -0.47), (0, -0.47),
                arrowprops={"arrowstyle": "-|>", "color": TEXT_LIGHT, "lw": 1.3,
                            "shrinkA": 0, "shrinkB": 0})  # fmt: skip
