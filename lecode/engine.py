"""
Moteur principal : orchestre fetch météo + calcul production + simulation batterie.

Usage simple :
    from lecode import run_site
    results = run_site(SiteConfig())

Usage étude paramétrique :
    from lecode import run_parametric_study
    df = run_parametric_study(param_grid)
"""
import math
import pandas as pd
import numpy as np
from itertools import product as iterproduct
from typing import Any

from .config import SiteConfig, SolarConfig, WindConfig, BatteryConfig, LOCATIONS
from .weather import fetch_weather
from .production import compute_solar, compute_wind_production
from .battery import simulate_battery
from .consumption import build_consumption_series
from .economics import compute_economics


# ─── Résultat d'une simulation ────────────────────────────────────────────────

class SiteResult:
    """Contient toutes les sorties d'une simulation pour un site."""

    def __init__(self, config: SiteConfig, hourly: pd.DataFrame, solar_flows: dict = None):
        self.config = config
        self.hourly = hourly  # DataFrame heure par heure, toute l'année
        self.solar_flows = solar_flows or {}  # énergies/pertes solaires annuelles (kWh)

    # ── Agrégats annuels ──────────────────────────────────────────────────────

    @property
    def annual_solar_kwh(self) -> float:
        return float(self.hourly["solar_w"].sum() / 1000)

    @property
    def annual_wind_kwh(self) -> float:
        return float(self.hourly["wind_w"].sum() / 1000)

    @property
    def annual_total_kwh(self) -> float:
        return self.annual_solar_kwh + self.annual_wind_kwh

    @property
    def annual_export_kwh(self) -> float:
        return float(self.hourly["export_kwh"].sum())

    @property
    def annual_charged_kwh(self) -> float:
        return float(self.hourly["charged_kwh"].sum())

    @property
    def annual_discharged_kwh(self) -> float:
        return float(self.hourly["discharged_kwh"].sum())

    @property
    def annual_consumption_kwh(self) -> float:
        return float(self.hourly["consumption_kwh"].sum())

    @property
    def annual_import_kwh(self) -> float:
        return float(self.hourly["import_kwh"].sum())

    @property
    def self_sufficiency_pct(self) -> float:
        """Part de la consommation couverte par le système (le reste est importé)."""
        cons = self.annual_consumption_kwh
        return float((1 - self.annual_import_kwh / cons) * 100) if cons > 0 else 0.0

    @property
    def self_consumption_pct(self) -> float:
        """Part de la production consommée sur place (le reste est exporté)."""
        prod = self.annual_total_kwh
        return float((1 - self.annual_export_kwh / prod) * 100) if prod > 0 else 0.0

    # ── Profils mensuels ──────────────────────────────────────────────────────

    def monthly_summary(self) -> pd.DataFrame:
        """Bilan mensuel : production, consommation, import/export (kWh)."""
        df = self.hourly.copy()
        df["month"] = df.index.month if hasattr(df.index, "month") else df["month"]
        return (
            df.groupby("month")
            .agg(
                solar_kwh=("solar_w", lambda x: x.sum() / 1000),
                wind_kwh=("wind_w", lambda x: x.sum() / 1000),
                consumption_kwh=("consumption_kwh", "sum"),
                import_kwh=("import_kwh", "sum"),
                export_kwh=("export_kwh", "sum"),
                charged_kwh=("charged_kwh", "sum"),
            )
            .round(1)
        )

    def hourly_avg_by_month(self) -> pd.DataFrame:
        """Profil horaire moyen par mois (W moyen par heure)."""
        df = self.hourly.copy()
        return (
            df.groupby(["month", "hour"])
            .agg(
                solar_w_avg=("solar_w", "mean"),
                wind_w_avg=("wind_w", "mean"),
                soc_pct_avg=("soc_pct", "mean"),
            )
            .round(1)
        )

    # ── Résumé texte ──────────────────────────────────────────────────────────

    def summary(self) -> str:
        lines = [
            f"{'─'*55}",
            f"  Site : {self.config.get_name()} ({self.config.year})",
            f"{'─'*55}",
            f"  Production solaire   : {self.annual_solar_kwh:>9,.0f} kWh/an",
            f"  Production éolienne  : {self.annual_wind_kwh:>9,.0f} kWh/an",
            f"  Total produit        : {self.annual_total_kwh:>9,.0f} kWh/an",
            f"  Consommation maison  : {self.annual_consumption_kwh:>9,.0f} kWh/an",
            f"{'─'*55}",
            f"  Importé du réseau    : {self.annual_import_kwh:>9,.0f} kWh/an",
            f"  Exporté au réseau    : {self.annual_export_kwh:>9,.0f} kWh/an",
            f"  Déchargé batterie    : {self.annual_discharged_kwh:>9,.0f} kWh/an",
            f"{'─'*55}",
            f"  Autosuffisance       : {self.self_sufficiency_pct:>8,.0f} %  (conso. couverte)",
            f"  Autoconsommation     : {self.self_consumption_pct:>8,.0f} %  (prod. utilisée)",
            f"{'─'*55}",
        ]
        return "\n".join(lines)


# ─── Simulation d'un site ─────────────────────────────────────────────────────

def run_site(config: SiteConfig, weather_df: pd.DataFrame = None) -> SiteResult:
    """
    Lance une simulation complète pour un site.

    Args:
        config     : SiteConfig du site à simuler
        weather_df : DataFrame météo pré-chargé (optionnel, évite un fetch API)

    Returns:
        SiteResult avec toutes les données horaires et agrégats
    """
    lat, lon = config.get_coords()

    # Fetch météo si non fourni
    if weather_df is None:
        weather_df = fetch_weather(lat, lon, config.year)

    # Calcul production
    solar_w, solar_flows = compute_solar(weather_df, config.solar, lat)
    wind_w = compute_wind_production(weather_df, config.wind)

    total_w = solar_w + wind_w

    # Consommation de la maison (kWh par heure)
    consumption_kwh = build_consumption_series(weather_df["datetime"], config.consumption)

    # Simulation batterie : bilan production / consommation, charge ET décharge
    bat_df = simulate_battery(total_w, consumption_kwh, config.battery)

    # Assemblage DataFrame horaire final
    hourly = pd.DataFrame({
        "datetime":        weather_df["datetime"].values,
        "month":           weather_df["month"].values,
        "hour":            weather_df["hour"].values,
        "ghi_wm2":         weather_df["shortwave_radiation"].values,
        "temp_c":          weather_df["temperature_2m"].values,
        "wind_ms":         weather_df["windspeed_10m"].values,
        "solar_w":         solar_w.values,
        "wind_w":          wind_w.values,
        "total_w":         total_w.values,
        "consumption_kwh": consumption_kwh.values,
        "soc_kwh":         bat_df["soc_kwh"].values,
        "soc_pct":         bat_df["soc_pct"].values,
        "charged_kwh":     bat_df["charged_kwh"].values,
        "discharged_kwh":  bat_df["discharged_kwh"].values,
        "import_kwh":      bat_df["import_kwh"].values,
        "export_kwh":      bat_df["export_kwh"].values,
    })
    hourly = hourly.set_index("datetime")

    return SiteResult(config, hourly, solar_flows=solar_flows)


# ─── Étude paramétrique ───────────────────────────────────────────────────────

def run_parametric_study(
    param_grid: dict[str, list[Any]],
    base_config: SiteConfig = None,
    save_csv: str = None,
    verbose: bool = True,
) -> pd.DataFrame:
    """
    Lance une étude paramétrique en faisant varier les paramètres sur une grille.

    Args:
        param_grid  : dict {nom_param: [valeurs]}, ex:
                        {
                          "location_key":    ["montreal", "quebec", "sept_iles"],
                          "solar.area_m2":   [20, 30, 50],
                          "solar.azimuth_deg": [150, 180, 210],
                          "wind.enabled":    [True, False],
                        }
                      Clés avec '.' accèdent aux sous-configs (solar, wind, battery).

        base_config : SiteConfig de base (défaults si None)
        save_csv    : chemin de fichier CSV pour sauvegarder les résultats (optionnel)
        verbose     : afficher la progression

    Returns:
        DataFrame avec une ligne par combinaison, colonnes = paramètres + KPIs annuels

    Exemple:
        grid = {
            "location_key": ["montreal", "quebec"],
            "solar.area_m2": [20, 40, 60],
            "solar.tilt_deg": [35, 45, 55],
        }
        df = run_parametric_study(grid)
        print(df.sort_values("annual_total_kwh", ascending=False).head(10))
    """
    if base_config is None:
        base_config = SiteConfig()

    # Construire toutes les combinaisons
    keys = list(param_grid.keys())
    values = list(param_grid.values())
    combos = list(iterproduct(*values))
    total = len(combos)

    if verbose:
        print(f"\n{'═'*55}")
        print(f"  Étude paramétrique : {total} combinaisons")
        print(f"  Paramètres variés  : {keys}")
        print(f"{'═'*55}\n")

    # Cache météo par (location, year) pour éviter les fetches répétés
    weather_cache: dict[tuple, pd.DataFrame] = {}
    results = []

    for idx, combo in enumerate(combos):
        # Construire config pour cette combinaison
        cfg = _clone_config(base_config)
        params_dict = {}

        for key, val in zip(keys, combo):
            _set_param(cfg, key, val)
            params_dict[key] = val

        # Cache météo
        lat, lon = cfg.get_coords()
        cache_key = (round(lat, 4), round(lon, 4), cfg.year)
        if cache_key not in weather_cache:
            if verbose:
                print(f"  Fetch météo pour {cfg.get_name()} {cfg.year}...")
            weather_cache[cache_key] = fetch_weather(lat, lon, cfg.year)

        weather_df = weather_cache[cache_key]

        # Simulation
        result = run_site(cfg, weather_df=weather_df)

        # Collecter les KPIs (énergie + économie)
        econ = compute_economics(result)
        row = {**params_dict,
               "site_name":              cfg.get_name(),
               "annual_solar_kwh":       round(result.annual_solar_kwh, 1),
               "annual_wind_kwh":        round(result.annual_wind_kwh, 1),
               "annual_total_kwh":       round(result.annual_total_kwh, 1),
               "annual_consumption_kwh": round(result.annual_consumption_kwh, 1),
               "annual_import_kwh":      round(result.annual_import_kwh, 1),
               "annual_export_kwh":      round(result.annual_export_kwh, 1),
               "annual_charged_kwh":     round(result.annual_charged_kwh, 1),
               "self_sufficiency_pct":   round(result.self_sufficiency_pct, 1),
               "self_consumption_pct":   round(result.self_consumption_pct, 1),
               "capital_cad":            round(econ.capital_cad, 0),
               "annual_savings_cad":     round(econ.annual_savings_cad, 0),
               "payback_years":          (round(econ.simple_payback_years, 1)
                                          if math.isfinite(econ.simple_payback_years) else None),
               "npv_cad":                round(econ.npv_cad, 0),
               "solar_peak_w":           round(float(result.hourly["solar_w"].max()), 0),
               "wind_peak_w":            round(float(result.hourly["wind_w"].max()), 0),
               }
        results.append(row)

        if verbose and (idx + 1) % 5 == 0 or (idx + 1) == total:
            print(f"  [{idx+1}/{total}] {cfg.get_name()} → "
                  f"{row['annual_total_kwh']:,.0f} kWh/an")

    df = pd.DataFrame(results)

    if save_csv:
        df.to_csv(save_csv, index=False)
        print(f"\n  ✓ Résultats sauvegardés : {save_csv}")

    return df


# ─── Helpers internes ─────────────────────────────────────────────────────────

def _clone_config(cfg: SiteConfig) -> SiteConfig:
    """Deep copy d'un SiteConfig."""
    import copy
    return copy.deepcopy(cfg)


def _set_param(cfg: SiteConfig, key: str, value: Any):
    """
    Applique un paramètre au config via clé pointée (ex: 'solar.area_m2').
    Supporte : location_key, year, solar.X, wind.X, battery.X
    """
    if "." in key:
        sub, attr = key.split(".", 1)
        sub_cfg = getattr(cfg, sub)
        setattr(sub_cfg, attr, value)
    else:
        setattr(cfg, key, value)