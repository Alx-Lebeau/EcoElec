"""Graphiques ECharts des slides : figures de données interactives dans reveal.js.

Usage dans un `slides.qmd`, cellule `#| output: asis` :

    from pyelec import echarts
    print(echarts.chart(echarts.mix_option(mix), height=440,
                        source="RTE (via ODRÉ)", date="2025"))

Le graphique est rendu par le navigateur (SVG) : texte à la police du deck,
infobulles, transitions. Les données sont calculées en Python depuis `data/`
et transmises en JSON. La bibliothèque est chargée depuis un CDN dans le site et
embarquée dans les decks autonomes (`embed-resources`). Les PDF (decktape)
capturent les graphiques sans animation.

Chargement : `ecoelec generer` ajoute `loader_html()` en fin de page (clé
`include-after-body`) aux decks dont un module appelle `echarts.chart(`, et non
la cellule du premier graphique, que les marques peuvent retirer du deck.

Organisation : `core` (bloc HTML, réglages et éléments de dessin communs), puis un
fichier par thème, qui reprend les figures matplotlib du module de même nom
(`pyelec.dispatch`, `pyelec.investment`, `pyelec.case_study`) : `system` (module
système), `economie` (schémas du cadre d'analyse, animés dans l'ordre du
raisonnement), `dispatch`, `horizons`,
`interconnection` et `storage` (court terme), `investment` (long terme), `case_study` (étude
de cas EnR), `balancing` (équilibrage). Les figures matplotlib restent la version statique (poly, TP).
"""

from pyelec.echarts.balancing import (
    activation_steps_options,
    capabilities_option,
    fcr_droop_option,
    forecast_gaps_option,
    frequency_option,
    imbalance_option,
    outage_option,
    position_steps_options,
    reserve_merit_option,
    reserve_needs_option,
    reserve_steps_options,
    weather_response_option,
)
from pyelec.echarts.case_study import (
    co2_screening_option,
    residual_duration_option,
    residual_reading_option,
    solar_dispatch_option,
    solar_price_duration_option,
    solar_profile_option,
    solar_value_option,
)
from pyelec.echarts.core import chart, fr, loader_html
from pyelec.echarts.dispatch import (
    equilibrium_option,
    exchange_option,
    fuel_prices_option,
    gas_cost_option,
    portfolio_option,
    supply_curve_option,
    voll_option,
)
from pyelec.echarts.economie import (
    fixed_and_variable_costs_option,
    long_run_marginal_cost_option,
    marginal_cost_zoom_option,
    marginal_utility_option,
    market_option,
    optimum_option,
    short_run_marginal_cost_option,
    usage_season_option,
    welfare_option,
)
from pyelec.echarts.horizons import forecast_errors_option, start_up_option
from pyelec.echarts.interconnection import two_zone_option
from pyelec.echarts.investment import (
    annuity_option,
    capture_price_option,
    chronological_load_option,
    lcoe_curves_option,
    lcoe_discount_option,
    load_duration_option,
    price_duration_option,
    rent_option,
    screening_curves_option,
    screening_method_option,
)
from pyelec.echarts.storage import storage_option
from pyelec.echarts.system import (
    capacity_option,
    load_variability_option,
    market_shares_option,
    mix_option,
    sector_donut_option,
)

__all__ = [
    "activation_steps_options",
    "annuity_option",
    "capabilities_option",
    "capacity_option",
    "capture_price_option",
    "chart",
    "chronological_load_option",
    "co2_screening_option",
    "equilibrium_option",
    "exchange_option",
    "fcr_droop_option",
    "fixed_and_variable_costs_option",
    "forecast_errors_option",
    "forecast_gaps_option",
    "fr",
    "frequency_option",
    "fuel_prices_option",
    "gas_cost_option",
    "imbalance_option",
    "lcoe_curves_option",
    "lcoe_discount_option",
    "load_duration_option",
    "load_variability_option",
    "loader_html",
    "long_run_marginal_cost_option",
    "marginal_cost_zoom_option",
    "marginal_utility_option",
    "market_option",
    "market_shares_option",
    "mix_option",
    "optimum_option",
    "outage_option",
    "portfolio_option",
    "position_steps_options",
    "price_duration_option",
    "rent_option",
    "reserve_merit_option",
    "reserve_needs_option",
    "reserve_steps_options",
    "residual_duration_option",
    "residual_reading_option",
    "screening_curves_option",
    "screening_method_option",
    "sector_donut_option",
    "short_run_marginal_cost_option",
    "solar_dispatch_option",
    "solar_price_duration_option",
    "solar_profile_option",
    "solar_value_option",
    "start_up_option",
    "storage_option",
    "supply_curve_option",
    "two_zone_option",
    "usage_season_option",
    "voll_option",
    "weather_response_option",
    "welfare_option",
]
