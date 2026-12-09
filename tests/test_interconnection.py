"""Exemple de deux pays interconnectés : flux, prix et rente de congestion."""

import pandas as pd
import pytest

from pyelec import interconnection


@pytest.fixture
def fleet():
    return interconnection.load_fleet()


def test_cas_de_l_exemple(fleet):
    cases = interconnection.load_cases()
    eq = {
        k: interconnection.equilibrium(fleet, r.demande_a, r.demande_b, r.capacite_echange)
        for k, r in cases.iterrows()
    }
    assert (eq["isoles"].flow, eq["isoles"].price_a, eq["isoles"].price_b) == (0, 20, 40)
    assert eq["sature"].saturated and eq["sature"].price_b == 30
    assert eq["sature"].rent == pytest.approx(10 * cases.loc["sature", "capacite_echange"])
    assert not eq["non-sature"].saturated
    assert eq["non-sature"].price_a == eq["non-sature"].price_b
    assert eq["non-sature"].rent == 0


def test_export_de_b_vers_a():
    fleet = pd.DataFrame(
        {
            "zone": ["A", "A", "B"],
            "moyen": ["A1", "A2", "B1"],
            "capacite": [2, 4, 5],
            "cout_variable": [10, 50, 30],
        }
    )
    eq = interconnection.equilibrium(fleet, demand_a=4, demand_b=1, capacity=1)
    assert eq.flow == -1 and eq.saturated
    assert (eq.price_a, eq.price_b) == (50, 30)
    eq = interconnection.equilibrium(fleet, demand_a=4, demand_b=1, capacity=3)
    # A n'a plus besoin de A2 : son prix, indéterminé entre 10 et 50, est celui de B.
    assert eq.flow == pytest.approx(-2) and eq.price_a == eq.price_b == 30
