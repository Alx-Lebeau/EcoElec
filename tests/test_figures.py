"""Figures et schémas de pyelec : dessin sans erreur, calculs affichés sur les slides."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from pyelec.schema import FADED, TAGS, _Ctx, grid_diagram


def test_dessin_toutes_options():
    for kwargs in [{}, {"labels": True}, {"highlight": {tag: "#123456" for tag in TAGS}}]:
        fig, ax = plt.subplots()
        grid_diagram(ax, **kwargs)
        assert ax.patches and ax.lines
        plt.close(fig)


def test_mise_en_evidence():
    ctx = _Ctx({"transport": "#123456", "nucleaire": None})
    assert ctx.color("#000000", "ligne-AB", ("transport", "lignes")) == "#123456"
    assert ctx.color("#e4a600", "nucleaire", ("production",)) == "#e4a600"
    assert ctx.color("#000000", "ligne-HTA", ("distribution",)) == FADED
    assert _Ctx(None).color("#abcdef", "x", ()) == "#abcdef"


def test_anneau_secteurs_regroupe_les_petits():
    import pandas as pd

    from pyelec.figures import sector_donut

    fig, ax = plt.subplots()
    conso = pd.Series(
        {"residentiel": 50.0, "industrie": 45.0, "agriculture": 3.0, "non-affecte": 2.0}
    )
    sector_donut(ax, conso)
    labels = [t.get_text().split("\n")[0] for t in ax.texts if "\n" in t.get_text()]
    assert labels == ["Résidentiel", "Industrie", "Autres"]
    plt.close(fig)


def test_capacite_et_production_meme_ordre():
    import pandas as pd

    from pyelec.figures import capacity_and_production

    fig = plt.figure()
    mix = pd.DataFrame(
        {
            "filiere": ["solaire", "nucleaire", "gaz"],
            "capacite_gw": [30.0, 63.0, 12.0],
            "production_twh": [33.0, 373.0, 16.0],
        }
    )
    capacity_and_production(fig, mix)
    left, right = fig.axes
    order = [t.get_text() for t in left.get_yticklabels()]
    assert order == ["Gaz", "Solaire", "Nucléaire"]  # production croissante, de bas en haut
    # même ordre à droite : axe des filières partagé ; barres = production croissante
    assert [round(p.get_width()) for p in right.patches] == [16, 33, 373]
    assert "105 GW" in left.get_title(loc="left") and "422 TWh" in right.get_title(loc="left")
    plt.close(fig)


def test_schemas_organisation():
    from pyelec.organisation import market_overview, new_figure, two_circuits

    fig, ax = new_figure()
    two_circuits(ax)
    texts = " ".join(t.get_text() for t in ax.texts)
    assert "Marché\nde gros" in texts and "Réseau de transport" in texts
    plt.close(fig)

    fig = plt.figure()
    market_overview(
        fig,
        [("Production", [("A", 0.7, "#000000"), ("B", 0.03, "#111111"), ("C", 0.27, "#222222")])],
        groups=[(0, "A et B", 0, 1)],
    )
    texts = {t.get_text() for ax in fig.axes for t in ax.texts}
    assert {"Fournisseurs", "Production", "A et B"} <= texts
    assert any(t.startswith("B\n3") for t in texts)  # segment étroit : libellé sous la barre
    plt.close(fig)


def test_flux_kirchhoff_triangle():
    from pyelec.lois import dc_flows

    flows = dc_flows([(0, 1), (0, 2), (2, 1)], [1.0, 1.0, 1.0], [300.0, -300.0, 0.0])
    assert [round(f) for f in flows] == [200, 100, 100]
    # une ligne deux fois plus impédante porte moins
    flows = dc_flows([(0, 1), (0, 2), (2, 1)], [2.0, 1.0, 1.0], [300.0, -300.0, 0.0])
    assert round(flows[0]) == 150 and round(flows[1]) == 150


def test_variabilite_pente_thermosensible():
    import pandas as pd

    from pyelec.figures import load_variability

    hours = pd.date_range("2025-01-01", "2025-12-31 23:00", freq="h")
    days = pd.date_range("2025-01-01", "2025-12-31", freq="D")
    temp = pd.Series(np.linspace(0, 25, len(days)), index=days)
    # 2 GW de plus par degré sous 15 °C, consommation plate au-dessus
    daily = 45 + 2 * np.clip(15 - temp, 0, None)
    load = pd.DataFrame(
        {
            "heure_locale": hours.strftime("%Y-%m-%d %H:%M"),
            "consommation_gw": daily.reindex(hours.normalize()).to_numpy(),
        }
    )
    temperature = pd.DataFrame({"date": days.strftime("%Y-%m-%d"), "temperature_c": temp.values})
    fig = plt.figure()
    assert abs(load_variability(fig, load, temperature) - 2) < 1e-6
    plt.close(fig)


def test_graphiques_economie():
    from pyelec import economie

    q, _ = economie.optimum_point()
    assert abs(economie.marginal_cost(q) - economie.marginal_utility_curve(q)) < 1e-9
    assert 0 < q < economie.Q_MAX
    # forme électrique : VOLL, puis partie affine sur laquelle tombe l'optimum
    qv, _ = economie.optimum_point(voll=True)
    assert abs(economie.marginal_cost(qv) - economie.marginal_utility_curve(qv, True)) < 1e-9
    assert economie.Q_RIGID < qv < economie.Q_SATED
    assert economie.marginal_utility_curve(0, voll=True) == economie.VOLL
    assert economie.marginal_utility_curve(economie.Q_MAX, voll=True) == 0
    for draw in [
        economie.fixed_and_variable_costs,
        economie.short_run_marginal_cost,
        economie.merit_order_steps,
        economie.long_run_marginal_cost,
        economie.marginal_utility,
        economie.welfare,
        economie.optimum,
        economie.market,
    ]:
        fig, ax = plt.subplots()
        draw(ax)
        assert ax.lines and not ax.get_xticks().size
        plt.close(fig)
    fig = plt.figure()
    economie.marginal_cost_zoom(fig)
    far, near = fig.axes
    assert near.get_xlim()[1] - near.get_xlim()[0] < far.get_xlim()[1] / 5  # vue rapprochée
    plt.close(fig)
    for voll in (False, True):
        fig, ax = plt.subplots()
        assert economie.optimum(ax, voll=voll) == economie.optimum_point(voll)
        economie.market(ax, voll=voll)
        economie.marginal_utility(ax, voll=voll)
        plt.close(fig)


def test_echarts_formateurs_et_typographie():
    """Options ECharts : JSON valide, formateurs « fn: » définis dans echarts.js, espaces insécables."""
    import json

    import pandas as pd

    from pyelec import echarts

    mix = pd.DataFrame(
        {
            "annee": [2024, 2024, 2025, 2025],
            "filiere": ["nucleaire", "solaire", "nucleaire", "solaire"],
            "capacite_gw": [63.0, 20.0, 63.0, 25.0],
            "production_twh": [360.0, 25.0, 370.0, 30.0],
        }
    )
    hours = pd.date_range("2025-01-01", "2025-12-31 23:00", freq="h")
    load = pd.DataFrame(
        {
            "heure_locale": hours.strftime("%Y-%m-%d %H:%M"),
            "consommation_gw": 50 + np.arange(len(hours)) % 24,
        }
    )
    days = pd.date_range("2025-01-01", "2025-12-31", freq="D")
    temperature = pd.DataFrame(
        {"date": days.strftime("%Y-%m-%d"), "temperature_c": np.linspace(0, 25, len(days))}
    )
    options = [
        echarts.mix_option(mix),
        echarts.sector_donut_option(
            pd.Series({"residentiel": 50.0, "industrie": 45.0, "agriculture": 3.0})
        ),
        echarts.load_variability_option(load, temperature)[0],
        echarts.market_shares_option(
            [("Production : test", [("A", 0.7, "#000"), ("B", 0.3, "#fff")])],
            groups=[(0, "G", 0, 0)],
        ),
    ]
    _check_options(options)
    assert " :" not in json.dumps(
        echarts.core._typography({"t": "Production : 3 %"}), ensure_ascii=False
    )


def _check_options(options):
    """JSON valide, formateurs « fn: » définis dans echarts.js."""
    import json
    import re

    from pyelec import ROOT, echarts

    script = (ROOT / "pyelec" / "echarts" / "echarts.js").read_text(encoding="utf-8")
    for option in options:
        block = echarts.chart(option, source="Test", date="2025")
        data = json.loads(re.search(r'application/json">(.*?)</script>', block).group(1))
        for name in set(re.findall(r'"fn:([\w-]+)"', json.dumps(data))):
            assert re.search(rf'(^|\s|"){re.escape(name)}"?:', script, re.MULTILINE), name


def test_echarts_court_terme():
    """Options du court terme, et équilibre identique à la version matplotlib."""
    from pyelec import bourse, dispatch, echarts

    fleet, demand = dispatch.load_fleet(), dispatch.load_demand()
    assets, clients = bourse.load_portfolio()
    _check_options(
        [
            echarts.gas_cost_option(dispatch.gas_plant_costs()),
            echarts.fuel_prices_option(dispatch.load_gas_prices(), dispatch.load_co2_prices()),
            echarts.supply_curve_option(fleet),
            echarts.voll_option(dispatch.load_voll_by_sector(), 33000.0),
            *(echarts.equilibrium_option(fleet, demand.loc[s], surplus=True) for s in demand.index),
            echarts.exchange_option(bourse.load_orders()),
            echarts.portfolio_option(assets),
            echarts.portfolio_option(assets, clients, answer=True),
        ]
    )
    for s in demand.index:
        fig, ax = plt.subplots()
        assert dispatch.equilibrium(ax, fleet, demand.loc[s]) == dispatch.solve_equilibrium(
            fleet, demand.loc[s]
        )
        plt.close(fig)


def test_echarts_long_terme():
    from pyelec import echarts, investment

    options = investment.load_options()
    shedding = investment.with_load_shedding(options, 3)
    load = investment.load_curve()
    ldc = investment.duration_curve(load)
    prices = investment.hourly_prices(shedding, load)
    rents = investment.inframarginal_rents(shedding, prices)
    hours = {"nucleaire": 7500, "ccg": 4000}
    _check_options(
        [
            echarts.lcoe_curves_option(options),
            echarts.lcoe_discount_option(investment.lcoe_by_rate(hours), hours),
            echarts.capture_price_option(investment.capture_price_example()),
            echarts.annuity_option(options, "nucleaire"),
            echarts.screening_curves_option(shedding, zoom=True),
            echarts.screening_curves_option(shedding, lower=True, breakeven=True),
            echarts.chronological_load_option(load),
            echarts.load_duration_option(ldc, (2000,)),
            echarts.screening_method_option(shedding, ldc),
            echarts.price_duration_option(prices, shedding),
            echarts.rent_option(prices, shedding, rents, "ccg"),
        ]
    )


def test_echarts_cas_enr():
    from pyelec import case_study, echarts

    case = case_study.load_case()
    levels = case_study.solar_levels()
    fleet = case_study.optimal_fleet(case)
    hourly = case_study.dispatch(case, {**fleet, "solaire": levels[0]})
    _check_options(
        [
            echarts.solar_profile_option(case.solar_cf),
            echarts.residual_duration_option(case, levels),
            echarts.solar_dispatch_option(hourly, "2025-07-07"),
            echarts.solar_price_duration_option(case, hourly, "nucleaire"),
            echarts.co2_screening_option(case.with_co2(0.0), 80.0),
            echarts.residual_reading_option(case, levels[1]),
            echarts.solar_value_option(case_study.solar_values(case, fleet, [10.0, 20.0])),
        ]
    )


def test_horizons():
    """Prévisions meilleures à courte échéance, démarrages compatibles avec le J-1."""
    from pyelec import echarts, horizons

    errors = horizons.load_forecast_errors()
    assert errors.index.min() == 1
    assert (errors.diff().dropna() > 0).all().all()  # l'erreur croît avec l'échéance
    times = horizons.load_start_up_times()
    assert list(times.index) == horizons.PLANTS
    spot = horizons.SPOT_LEAD_HOURS[0] * 60
    assert (times.drop("nucleaire")["max_minutes"] < spot).all()
    assert times.loc["nucleaire", "max_minutes"] > spot  # nucléaire à froid : plus que le J-1
    fig, (a, b, c) = plt.subplots(1, 3)
    horizons.forecast_errors(a, errors)
    horizons.start_up_times(b, times)
    horizons.market_timeline(c)
    plt.close(fig)
    assert echarts.forecast_errors_option(errors)["series"]
    assert echarts.start_up_option(times)["series"]


def test_echarts_schemas_economiques():
    """Schémas du cadre en ECharts : options valides, mêmes points remarquables que matplotlib."""
    from pyelec import echarts, economie

    _check_options(
        [
            echarts.fixed_and_variable_costs_option(),
            echarts.short_run_marginal_cost_option(),
            echarts.long_run_marginal_cost_option(),
            echarts.marginal_utility_option(),
            echarts.marginal_utility_option(voll=True),
            echarts.welfare_option(),
            *(
                echarts.optimum_option(voll=v, known=k)
                for v in (False, True)
                for k in (False, True)
            ),
            *(echarts.market_option(voll=v) for v in (False, True)),
        ]
    )
    q, v = economie.optimum_point()
    dots = [
        s["data"][0]["value"]
        for s in echarts.optimum_option()["series"]
        if s["type"] == "scatter" and s.get("symbolSize") == 13
    ]
    assert dots == [[q, v]]
    # Courbes déjà vues : dessinées sans animation
    curves = [s for s in echarts.market_option(known=True)["series"] if s["type"] == "line"]
    assert all(s.get("animation") is False for s in curves if s.get("data"))


def test_echarts_mise_en_scene():
    """`core.stage` : phases successives, phases non jouées dessinées d'emblée ; options des
    decks court terme et long terme valides avec et sans animation."""
    from pyelec import bourse, dispatch, echarts, investment
    from pyelec.echarts.core import stage

    a, b, c = ({"type": "line"} for _ in range(3))
    stage([("un", [[a], [b]], 300), ("deux", [[c]], 0)])
    assert (a["animationDelay"], b["animationDelay"], c["animationDelay"]) == (0, 300, 1100)
    a, c = {"type": "line"}, {"type": "line", "markLine": {}}
    stage([("un", [[a]], 0), ("deux", [[c]], 0)], play=("deux",))
    assert a["animation"] is False and c["markLine"]["animationDelay"] == 0
    assert c["markLine"]["animation"] is True

    fleet, demand = dispatch.load_fleet(), dispatch.load_demand()
    assets, clients = bourse.load_portfolio()
    shed = investment.with_load_shedding(
        investment.load_options(), investment.load_reliability()["critere_defaillance"]
    )
    ldc = investment.duration_curve(investment.load_curve())
    prices = investment.hourly_prices(shed, investment.load_curve())
    rents = investment.inframarginal_rents(shed, prices)
    options = [
        echarts.supply_curve_option(fleet),
        echarts.gas_cost_option(dispatch.gas_plant_costs(), play=False),
        echarts.equilibrium_option(fleet, demand.loc["normale"], surplus=True, play=("surplus",)),
        echarts.equilibrium_option(fleet, demand.loc["tendue"], play=()),
        echarts.portfolio_option(assets, clients, answer=True, play=("reponse",)),
        echarts.screening_curves_option(shed, lower=True, breakeven=True, play=("enveloppe",)),
        echarts.screening_curves_option(shed, zoom=True),
        echarts.screening_method_option(shed, ldc, play=("tranches",)),
        echarts.rent_option(prices, shed, rents, "ccg", play=("rente", "barres")),
    ]
    _check_options(options)


def test_echarts_interconnexion_et_stockage():
    """Options valides, étapes du stockage dans l'ordre question, dispatch, cadres."""
    from pyelec import echarts, interconnection, storage

    fleet, cases = interconnection.load_fleet(), interconnection.load_cases()
    _check_options([echarts.two_zone_option(fleet, c) for _, c in cases.iterrows()])
    isolated = str(echarts.two_zone_option(fleet, cases.loc["isoles"]))
    assert "flux" not in isolated and "prix : 40 €/MWh" in isolated

    case = storage.load_case("prix-charge")
    result = storage.dispatch(case)
    frame = ("prix", 1, 3, 80, 100)
    options = echarts.storage_option(case, result, (frame,))
    _check_options([options])
    names = [{s.get("id") for s in o["series"]} for o in options]
    assert "prix" not in names[0] and "decharge" not in names[0]  # la question sans la réponse
    assert "Prix" not in str(options[0]["series"][-1])
    assert "prix" in names[1] and "cadre-prix-1" in names[2] - names[1]
    assert echarts.chart(options).count("etape-echart") == 2


def test_echarts_exemple_et_schemas_du_court_terme():
    import pandas as pd

    from pyelec import DATA_DIR, echarts

    fleet = pd.read_csv(DATA_DIR / "exemple" / "merit-order-illustratif.csv")
    supply = echarts.supply_curve_option(fleet, demand=125)
    _check_options(
        [
            supply,
            echarts.capacity_option(fleet),
            echarts.marginal_cost_zoom_option(),
            echarts.usage_season_option(),
        ]
    )
    assert [125, 80] in [d["value"] for s in supply["series"] for d in s["data"] if "value" in d]
