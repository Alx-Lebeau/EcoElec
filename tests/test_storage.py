"""Formation des prix avec un stockage : dispatch et prix des trois cas de l'exemple."""

import pytest

from pyelec import storage


def run(name):
    case = storage.load_case(name)
    return case, storage.dispatch(case)


@pytest.mark.parametrize("name", ["decharge-multiple", "prix-decharge", "prix-charge"])
def test_equilibre_et_etat_de_charge(name):
    case, r = run(name)
    supply = r[list(case.units["moyen"])].sum(axis=1) + r["decharge"] - r["charge"]
    assert supply.to_numpy() == pytest.approx(r["demande"].to_numpy())
    assert r["etat_charge"].between(-1e-9, case.battery.energy + 1e-9).all()
    # cycle : l'énergie chargée, au rendement près, est restituée
    assert r["charge"].sum() * case.battery.efficiency == pytest.approx(r["decharge"].sum())


def test_pointe_au_prix_de_l_effacement():
    _, r = run("decharge-multiple")
    peak = r["decharge"] > 1e-6
    assert (r.loc[peak, "prix"] == 120).all()


def test_prix_de_decharge_fixe_par_la_charge():
    case, r = run("prix-decharge")
    assert r["effacement"].sum() == pytest.approx(0)
    assert r["prix"].max() == pytest.approx(80 / case.battery.efficiency)


def test_prix_de_charge_fixe_par_la_decharge():
    case, r = run("prix-charge")
    charging = r["charge"] > 1e-6
    assert r.loc[charging, "prix"].to_numpy() == pytest.approx(120 * case.battery.efficiency)
