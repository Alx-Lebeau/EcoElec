"""Équilibrage : réponse à la météo et arrêt fortuit."""

import json

import matplotlib.pyplot as plt
import pandas as pd
import pytest

from pyelec import DATA_DIR, balancing, balancing_timeline, echarts, reserves


def test_production_moyenne_croit_avec_la_meteo():
    data = balancing.load_weather_response()
    for plant in balancing.RESPONSES:
        assert balancing.mean_response(data, plant).is_monotonic_increasing


def test_resume_de_la_panne():
    notices, output = balancing.load_outage()
    s = balancing.outage_summary(notices, output)
    assert s["first_days"] == pytest.approx(1)
    assert 8 < s["days"] < 9
    assert s["postponed"] == 9
    assert s["notice_minutes"] == 4
    assert s["lost_mw"] == pytest.approx(notices["puissance_max_mw"].iloc[0], rel=0.05)
    assert output[s["start"] + pd.Timedelta(hours=1) : s["end"] - pd.Timedelta(hours=1)].max() == 0


def test_erreurs_de_prevision():
    gaps = balancing.load_forecast_gaps()
    total = sum(balancing.gap_values(gaps, c).reindex(gaps.index).fillna(0)
                for c in ("conso", "eolien", "solaire"))  # fmt: skip
    assert (total - gaps["residuelle"]).abs().max() < 1e-9
    s = balancing.forecast_gap_summary(gaps)
    assert (s["low"] < 0).all() and (s["high"] > 0).all()
    # Compensation partielle entre les trois erreurs
    parts = s.loc[["conso", "eolien", "solaire"], "mean_abs"]
    assert parts.max() < s.loc["residuelle", "mean_abs"] < parts.sum()


def test_graphiques_serialisables():
    reserve_inputs = balancing.load_reserve_needs(), balancing.load_mfrr_profile()
    folder = DATA_DIR / "consommation"
    load = pd.read_csv(folder / "courbe-charge-2025.csv")
    temperature = pd.read_csv(folder / "temperature-2025.csv")
    for option in (
        echarts.weather_response_option(load, temperature, balancing.load_weather_response()),
        echarts.forecast_gaps_option(balancing.load_forecast_gaps(), "2026-10-05"),
        echarts.outage_option(*balancing.load_outage()),
        echarts.frequency_option(*balancing.load_frequency()),
        echarts.reserve_needs_option(*reserve_inputs),
        echarts.capabilities_option(balancing.load_capabilities()),
    ):
        html = echarts.chart(option)
        assert "NaN" not in html
        json.loads(html.split('type="application/json">')[1].split("</script>")[0])


def test_frises_de_la_sequence():
    d = balancing_timeline.load_deadlines()
    assert d.notna().all() and (d < 0).all()
    assert d[["capacite-fcr", "capacite-afrr", "capacite-mfrr"]].max() < d["spot"]
    assert balancing_timeline.clock_label(d["programmes"]) == "16 h 30"
    assert balancing_timeline.clock_label(d["offres-energie"]) == "13 h 35"
    fig, axes = plt.subplots(3)
    balancing_timeline.sequence(axes[0], d)
    balancing_timeline.operational_window(axes[1], d)
    balancing_timeline.stylised_sequence(axes[2], highlight={"capacite"})
    plt.close(fig)


def test_la_frequence_montre_la_panne():
    notices, output = balancing.load_outage()
    night, month = balancing.load_frequency()
    drop, size = balancing.frequency_drop(night)
    start = balancing.outage_summary(notices, output)["start"]
    assert abs(drop - start) < pd.Timedelta(minutes=1)
    assert 40 < size < 60
    assert month.sum() > 0.99 * 31 * 24 * 3600
    s = balancing.frequency_summary(month)
    assert 0.9 < s["share"] < 1 and s["largest"] < 200


def test_capacites_de_reglage():
    c = balancing.load_capabilities()
    assert (c["afrr_max"] <= 100).all() and (c["afrr_min"] <= c["afrr_max"]).all()
    assert c.loc["hydraulique", "afrr_max"] == 100
    assert c.loc["tac", "afrr_max"] == 65  # plage entre puissance minimale et maximale
    # Bande de réglage du parc français : en deçà de la limite technique
    assert c.loc["nucleaire-france", "afrr_max"] < c.loc["nucleaire", "afrr_max"]


def test_schemas_de_dimensionnement():
    fig, (a, b) = plt.subplots(1, 2)
    reserves.largest_outage(a)
    reserves.deviation_quantile(b)
    plt.close(fig)


def test_exemple_du_cout_d_opportunite():
    fleet, demand, need = reserves.load_example()
    base, spot, free = reserves.dispatch_with_reserve(fleet, demand, 0)
    assert (spot, free) == (90, 0)
    # Moyen marginal sans limite : réserve gratuite, production inchangée
    loose, _, price = reserves.dispatch_with_reserve(fleet, demand, need, unlimited="ccg")
    assert price == 0 and loose["production_gw"].equals(base["production_gw"])
    # Limites réelles : le nucléaire retient, le prix est sa marge perdue
    tight, spot, price = reserves.dispatch_with_reserve(fleet, demand, need)
    assert tight.loc["nucleaire", "reserve_gw"] > 0 and tight.loc["tac", "production_gw"] == 0
    assert price == spot - fleet.loc["nucleaire", "cout_variable"]
    assert reserves.production_cost(fleet, tight) > reserves.production_cost(fleet, base)
    for stage, (result, p) in {"sans": (base, 90), "cout": (tight, spot)}.items():
        json.dumps(echarts.reserve_merit_option(fleet, result, p, stage))
    json.dumps(echarts.reserve_merit_option(fleet, loose, 90, "gratuite"))


def test_etapes_du_remplissage():
    fleet, demand, need = reserves.load_example()
    steps = reserves.allocation_steps(fleet, demand, need)
    assert [s["unit"] for s in steps] == [None, "ccg", "charbon", "nucleaire"]
    assert steps[-1]["filled"] == need
    optimum, _, _ = reserves.dispatch_with_reserve(fleet, demand, need)
    pd.testing.assert_frame_equal(steps[-1]["result"], optimum)
    for s in steps:  # la demande reste servie à chaque étape
        assert s["result"]["production_gw"].sum() == pytest.approx(demand)


def test_animation_du_remplissage():
    fleet, demand, need = reserves.load_example()
    steps = reserves.allocation_steps(fleet, demand, need)
    options = echarts.reserve_steps_options(fleet, steps, need, 90)
    assert len(options) == len(steps)
    # Même structure à chaque étape : ECharts anime le passage
    shapes = {
        tuple(len(s.get("data", [])) for s in o["series"] if s["type"] == "custom") for o in options
    }
    assert len(shapes) == 1
    html = echarts.chart(options)
    assert html.count("etape-echart") == len(steps) - 1
    json.dumps(options)


def test_animation_sans_libelles_baladeurs():
    fleet, demand, need = reserves.load_example()
    options = echarts.reserve_steps_options(
        fleet, reserves.allocation_steps(fleet, demand, need), need, 90
    )
    # Chaque série garde le même nombre d'éléments, et les libellés fixes ne changent pas
    counts = {
        tuple(len(s.get("data") or s.get("markLine", {}).get("data", [])) for s in o["series"])
        for o in options
    }
    assert len(counts) == 1
    assert all(o["series"][3] == options[0]["series"][3] for o in options)  # libellés fixes


def test_loi_de_reglage_primaire():
    option = echarts.fcr_droop_option()
    points = option["series"][1]["data"]
    assert points[1] == [-balancing.FCR_FULL_MHZ, 1] and points[2] == [balancing.FCR_FULL_MHZ, -1]
    json.dumps(option)


def test_position_pour_offrir_de_la_reserve():
    plant = reserves.load_plant()
    r = plant["constructive_mw"]
    assert r == plant["rampe_pct_min"] / 100 * plant["puissance_max_mw"] * plant["delai_min"]
    for direction in ("hausse", "baisse"):
        steps = reserves.position_steps(plant, direction)
        # la réserve n'est possible qu'une fois la centrale en position
        assert [s["feasible"] for s in steps] == [False, False, True, True]
        assert steps[-1]["cost"] > 0
        options = echarts.position_steps_options(plant, steps, direction)
        counts = {
            tuple(len(s.get("data") or s["markLine"]["data"]) for s in o["series"]) for o in options
        }
        assert len(counts) == 1
        assert all(o["series"][3] == options[0]["series"][3] for o in options)
        json.dumps(options)
    up, down = (reserves.position_steps(plant, d)[-1] for d in ("hausse", "baisse"))
    assert up["power"] == plant["puissance_max_mw"] - r
    assert down["power"] == plant["puissance_min_mw"] + r


def test_synthese_des_aleas():
    notices, output = balancing.load_outage()
    parts = balancing.load_imbalance(
        balancing.load_forecast_gaps(), notices, output, "2026-10-12", 4
    )
    assert len(parts) == 96 and parts.notna().all().all()
    # Panne du 14, à 1 h : rien avant, tout le jour, puis le spot du 15 en tient compte
    lost = parts["panne"]
    assert (lost[:"2026-10-14 00:59"] == 0).all() and (lost["2026-10-15"] == 0).all()
    assert lost["2026-10-14 02:00":"2026-10-14 23:00"].to_numpy() == pytest.approx(-1.264)
    json.dumps(echarts.imbalance_option(parts))


def test_activation_dans_la_bande():
    plant = reserves.load_plant()
    path = reserves.activation_path(plant)
    top, r = plant["puissance_max_mw"], plant["constructive_mw"]
    assert path.between(top - 2 * r, top).all() and path.max() - path.min() > r
    assert top - 2 * r >= plant["puissance_min_mw"]
    html = echarts.chart(echarts.activation_steps_options(plant))
    assert html.count("etape-echart") == 2
