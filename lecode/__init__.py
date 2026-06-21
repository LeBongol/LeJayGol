"""
Package lecode — moteur d'analyse énergétique résidentielle.

Exports pratiques :
    from lecode import SiteConfig, run_site, run_parametric_study
    from lecode import load_consumption_csv, compute_economics, energy_flows
    from lecode import geocode, save_json, load_json
"""
from .config import (
    SiteConfig, SolarConfig, WindConfig, BatteryConfig, ConsumptionConfig,
    TariffConfig, CostConfig, EconomicsConfig, LOCATIONS,
)
from .consumption import build_consumption_series, load_consumption_csv
from .economics import compute_economics, EconomicsResult
from .flows import energy_flows
from .geocoding import geocode
from .serialization import to_dict, from_dict, save_json, load_json
from .engine import run_site, run_parametric_study, SiteResult

__all__ = [
    "SiteConfig", "SolarConfig", "WindConfig", "BatteryConfig", "ConsumptionConfig",
    "TariffConfig", "CostConfig", "EconomicsConfig", "LOCATIONS",
    "build_consumption_series", "load_consumption_csv",
    "compute_economics", "EconomicsResult", "energy_flows", "geocode",
    "to_dict", "from_dict", "save_json", "load_json",
    "run_site", "run_parametric_study", "SiteResult",
]
