"""Parcours vus depuis les slides : adresse sur le site, QR code, plan des séances.

Sert aux introductions de parcours (`parcours/textes/`), qui présentent le parcours
au public : tout vient du fichier du parcours, des modules et de `_quarto.yml`.
"""

import datetime
import re

import segno
import yaml

from pyelec.paths import ROOT


def site_url() -> str:
    """Adresse du site du cours (`site-cours` de `_quarto.yml`), sans barre finale."""
    config = yaml.safe_load((ROOT / "_quarto.yml").read_text(encoding="utf-8"))
    return str(config["site-cours"]).rstrip("/")


def track_url(name: str) -> str:
    """Page d'un parcours sur l'accueil du site."""
    return f"{site_url()}/index.html#/parcours/{name}"


def qr_svg(url: str, scale: int = 8) -> str:
    """QR code de `url` en SVG à insérer dans la page (cellule `output: asis`)."""
    return segno.make(url, error="m").svg_inline(scale=scale, dark="#1c2230", border=2)


def _module_title(module_id: str) -> str:
    meta = yaml.safe_load((ROOT / "modules" / module_id / "module.yml").read_text(encoding="utf-8"))
    return meta["titre"]


def _sections(module_id: str) -> list[str]:
    """Titres des sections d'un module (slides intercalaires de `slides.qmd`)."""
    text = (ROOT / "modules" / module_id / "slides.qmd").read_text(encoding="utf-8")
    return re.findall(r"^## (.+?) \{[^}]*\.intercalaire[^}]*\}\s*$", text, flags=re.MULTILINE)


def sessions(name: str) -> list[dict]:
    """Séances d'un parcours : `titre`, et `modules`, liste de (titre, sections)."""
    raw = yaml.safe_load((ROOT / "parcours" / f"{name}.yml").read_text(encoding="utf-8"))
    result = []
    for session in raw["seances"]:
        ids = [m if isinstance(m, str) else next(iter(m)) for m in session["modules"]]
        result.append(
            {"titre": session["titre"], "modules": [(_module_title(i), _sections(i)) for i in ids]}
        )
    return result


def _typography(text: str) -> str:
    """Espaces insécables du français dans le HTML brut, que `typographie.lua` ne voit
    pas : insécable avant « : », fine insécable avant « ; ! ? »."""
    return re.sub(r" ([;!?])", "\u202f\\1", text.replace(" :", "\u00a0:"))


DAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
          "septembre", "octobre", "novembre", "décembre")  # fmt: skip


def french_date(day: str, moment: str = "") -> str:
    """« 2026-12-09 », « matin » → « mercredi 9 décembre, matin »."""
    d = datetime.date.fromisoformat(day)
    text = f"{DAYS[d.weekday()]} {d.day}{'er' if d.day == 1 else ''} {MONTHS[d.month - 1]}"
    return f"{text}, {moment}" if moment else text


def plan_html(
    name: str, dates: list[tuple[str, str]], speakers: dict[int, str] | None = None
) -> str:
    """Plan des séances en cartes HTML (classe `plan-seances`) : date, titre, modules et
    leurs sections. `dates` : une date par séance, dans l'ordre, (« AAAA-MM-JJ »,
    moment de la journée). `speakers` : intervenant d'une séance assurée par quelqu'un
    d'autre, par numéro de séance. Un module seul qui porte le titre de sa séance n'est
    pas répété."""
    speakers = speakers or {}
    cards = []
    for k, (session, date) in enumerate(zip(sessions(name), dates, strict=True), start=1):
        modules = session["modules"]
        if len(modules) == 1 and modules[0][0] == session["titre"]:
            modules = [(s, []) for s in modules[0][1]]
        items = "".join(
            f"<li>{title}"
            + ("<ul>" + "".join(f"<li>{s}</li>" for s in parts) + "</ul>" if parts else "")
            + "</li>"
            for title, parts in modules
        )
        cards.append(
            f'<div class="seance"><div class="date">Séance {k} · {french_date(*date)}</div>'
            f"<strong>{session['titre']}</strong>"
            + (
                f'<div class="intervenant">Séance assurée par {speakers[k]}</div>'
                if k in speakers
                else ""
            )
            + (f"<ul>{items}</ul>" if items else "")
            + "</div>"
        )
    # Bloc HTML brut : pandoc ne réinterprète pas les listes imbriquées.
    html = _typography("".join(cards))
    return f'```{{=html}}\n<div class="plan-seances">{html}</div>\n```'
