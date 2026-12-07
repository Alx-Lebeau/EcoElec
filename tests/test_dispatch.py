"""Tests du court terme illustratif (pyelec.dispatch)."""

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
import pytest

from pyelec import dispatch, palette

FLEET = pd.DataFrame(
    {
        "filiere": ["ccg", "renouvelable", "nucleaire"],
        "capacite": [10, 20, 40],
        "cout_variable": [90.0, 0.0, 30.0],
    }
)


def test_gas_plant_costs_formula():
    costs = dispatch.gas_plant_costs()
    plants = dispatch.load_gas_plants()
    p_gas, p_co2 = costs.attrs["prix_gaz"], costs.attrs["prix_co2"]
    for plant, row in plants.iterrows():
        expected = (p_gas + row.facteur_emission * p_co2) / row.rendement + row.vom
        assert costs.loc[plant, "total"] == pytest.approx(expected)
    assert costs.loc["tac", "total"] > costs.loc["ccg", "total"]


def test_merit_order_sorted():
    ordered = dispatch.merit_order(FLEET)
    assert list(ordered["filiere"]) == ["renouvelable", "nucleaire", "ccg"]
    assert list(ordered["fin"]) == [20, 60, 70]


def test_equilibrium_marginal_plant():
    _, ax = plt.subplots()
    eq = dispatch.equilibrium(ax, FLEET, pd.Series({"non_flexible": 60, "flexible": 8}))
    assert eq.marginal == "ccg" and eq.price == 90.0 and eq.unserved == 0
    assert 60 < eq.quantity < 70


def test_equilibrium_scarcity():
    _, ax = plt.subplots()
    eq = dispatch.equilibrium(ax, FLEET, pd.Series({"non_flexible": 75, "flexible": 8}))
    assert eq.scarcity and eq.marginal is None
    assert eq.quantity == 70 and eq.unserved == 5


def test_fleet_files_consistent():
    fleet = dispatch.load_fleet()
    assert fleet["cout_variable"].notna().all()
    assert dispatch.load_demand().loc["tendue", "non_flexible"] > fleet["capacite"].sum()


def test_gas_plants_consistent_basis():
    """Émissions par MWh électrique identiques en base PCS et en base PCI."""
    plants = dispatch.load_gas_plants()
    gas = dispatch.load_natural_gas()
    per_mwh_e = plants["facteur_emission"] / plants["rendement"]
    expected = gas["facteur_emission_pci"] / plants["rendement_pci"]
    assert per_mwh_e.to_numpy() == pytest.approx(expected.to_numpy())


def test_hydro_steps_bracket_gas_plants():
    """Lacs : valeur d'usage moyenne juste avant les CCG, haute juste avant les TAC,
    STEP entre les CCG et la valeur haute."""
    order = list(dispatch.merit_order(dispatch.load_fleet())["filiere"])
    assert order.index("nucleaire") < order.index("lacs-moyen") == order.index("ccg") - 1
    assert order.index("ccg") < order.index("step") < order.index("lacs-haut")
    assert order.index("lacs-haut") == order.index("tac") - 1


def test_short_label():
    assert dispatch.short_label("lacs-haut") == "Lacs"
    assert dispatch.short_label("ccg") == "CCG"


def test_family():
    assert palette.family("step") == palette.family("fil-eau") == "hydraulique"
    assert palette.family("ccg") is None


def test_spaced_ticks():
    assert dispatch.spaced_ticks([15, 20, 65, 69, 79, 82, 87], 5.2) == [20, 69, 79, 87]


def test_voll_by_sector_brackets_retained_value():
    from pyelec import investment

    sectors = dispatch.load_voll_by_sector()
    voll = investment.load_voll() / 1000
    assert sectors.min() < voll < sectors.max()
    assert list(sectors) == sorted(sectors, reverse=True)


def test_co2_prices_low_period():
    co2 = dispatch.load_co2_prices()
    assert co2.index.is_monotonic_increasing and co2.index[0].year == 2009
    first, last = dispatch.low_co2_period(co2)
    assert (co2[first:last] < 10).all() and first.year <= 2012 and last.year >= 2017
