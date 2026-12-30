"""Schémas SVG intégrés aux slides : étapes, recoloration, identifiants."""

import re
import xml.etree.ElementTree as ET

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pytest

from pyelec import (
    balancing_timeline,
    dispatch,
    economie,
    horizons,
    investment,
    lois,
    organisation,
    reserves,
    schema,
    svg,
)


def parse(block: str) -> ET.Element:
    """Élément <div> du bloc HTML brut (XML valide)."""
    assert block.startswith("```{=html}\n") and block.endswith("\n```")
    body = block.removeprefix("```{=html}\n").removesuffix("\n```")
    return ET.fromstring(re.sub(r"xmlns(:\w+)?=\"[^\"]*\"|xlink:", "", body))


def steps(block: str) -> set[int]:
    return {int(n) for n in re.findall(r"--etape: (\d+)", block)}


def diagram(**kwargs) -> plt.Figure:
    fig, ax = schema.new_figure()
    schema.grid_diagram(ax, **kwargs)
    return fig


def test_texte_reel_et_identifiants_propres():
    a = svg.inline(diagram(labels=True), "A & B", "schema-focus")
    b = svg.inline(diagram(), "Autre")
    root = parse(a)
    assert root.get("class") == "schema-svg schema-focus"
    assert root[0].get("aria-label") == "A & B" and root[0].get("viewBox")
    assert root[0].get("width") is None
    assert "<style" not in a  # règle CSS qui vaudrait pour toute la page
    assert "centrale nucléaire" in [t.text for t in root.iter("text")]
    ids_a, ids_b = (set(re.findall(r'\bid="([^"]+)"', s)) for s in (a, b))
    assert ids_a and not ids_a & ids_b
    assert not steps(a)


def test_recoloration():
    colors = {"production": None}
    block = svg.inline(diagram(highlight=colors), "x", before=diagram())
    assert f"stroke: {schema.FADED}" in block and "--de-stroke: #1e293b" in block
    assert "recolore" not in svg.inline(diagram(), "x", before=diagram())
    with pytest.raises(ValueError):
        svg.inline(diagram(labels=True), "x", before=plt.figure())


def test_etapes_des_schemas():
    def panel(draw, *args):
        fig, ax = plt.subplots()
        draw(ax, *args)
        return steps(svg.inline(fig, "x"))

    fleet, plants = dispatch.load_fleet(), dispatch.load_gas_plants()
    assert panel(dispatch.fleet_and_demand, fleet, 60.0) == {1}
    assert panel(dispatch.gas_plant_flow, plants.loc["ccg"]) == {1, 2, 3, 4}
    assert panel(economie.usage_choice) == {1, 2}
    assert panel(horizons.market_timeline) == {1, 2, 3, 4}
    assert panel(investment.investment_loop) == {1, 2, 3, 4, 5, 6}
    assert panel(organisation.two_circuits) == {1, 2, 3}
    fig = plt.figure()
    lois.physical_laws(fig)
    assert steps(svg.inline(fig, "x")) == {1, 2, 3, 4, 5, 6}

    deadlines = balancing_timeline.load_deadlines()
    assert panel(balancing_timeline.sequence, deadlines) == {1, 2, 3, 4, 5}
    assert panel(balancing_timeline.operational_window, deadlines) == {1, 2, 3, 4, 5}
    assert panel(balancing_timeline.stylised_sequence) == {1, 2, 3, 4, 5, 6}
    assert panel(reserves.largest_outage) == {1}
    assert panel(reserves.deviation_quantile) == {2, 3}

    assert panel(balancing_timeline.spot_to_real_time, deadlines) == {1, 2, 3}


def test_etapes_au_clic():
    fig, ax = plt.subplots()
    balancing_timeline.sequence(ax, balancing_timeline.load_deadlines())
    block = svg.inline(fig, "x", first_fragment=2)
    parse(block)
    indices = {int(n) for n in re.findall(r'data-fragment-index="(\d+)"', block)}
    assert indices == {2, 3, 4, 5, 6} and not steps(block)


def test_frise_stylisee_estompee():
    def frieze(highlight):
        fig, ax = plt.subplots()
        balancing_timeline.stylised_sequence(ax, highlight)
        return fig

    block = svg.inline(frieze({"capacite", "activation"}), "x", before=frieze(None))
    assert "recolore" in block and not steps(block)  # frise déjà vue : couleurs seulement


def test_source():
    assert "Source\u00a0: RTE, 2025" in svg.inline(diagram(), "x", source="RTE", date="2025")
