"""
Volet économique : valorise les achats au réseau et la revente du surplus.

  - Achat (import)  : Tarif D d'Hydro-Québec — redevance fixe + 2 paliers/jour.
  - Vente (export)  : surplus revendu au PRIX DU MARCHÉ horaire (par défaut),
                      ou crédité en MESURAGE NET au tarif de détail.

Le surplus exporté correspond à l'énergie produite en trop QUAND la batterie est
déjà pleine — déjà calculé par la simulation batterie (colonne export_kwh).

Calcule : facture avec/sans système, économies annuelles, coût d'installation,
retour sur investissement (payback simple) et valeur actuelle nette (VAN/NPV).
"""
import numpy as np
import pandas as pd

from .config import TariffConfig, CostConfig, EconomicsConfig


# ─── Briques de calcul ────────────────────────────────────────────────────────

def _tiered_import_cost(energy_kwh: pd.Series, tariff: TariffConfig) -> float:
    """Coût d'achat avec paliers journaliers (1er palier = N kWh/jour moins cher)."""
    daily = energy_kwh.groupby(energy_kwh.index.date).sum().values
    tier1 = np.minimum(daily, tariff.tier1_kwh_per_day)
    tier2 = np.maximum(daily - tariff.tier1_kwh_per_day, 0.0)
    return float((tier1 * tariff.tier1_price_cad + tier2 * tariff.tier2_price_cad).sum())


def _export_revenue(export_kwh: pd.Series, total_import_kwh: float,
                    tariff: TariffConfig) -> float:
    """Revenu de la revente du surplus selon le mode choisi."""
    if tariff.export_mode == "net_metering":
        # Mesurage net : crédits kWh au tarif marginal, plafonnés à la conso importée
        # (au-delà, les crédits sont perdus à la date anniversaire chez Hydro-Québec).
        credited = min(float(export_kwh.sum()), total_import_kwh)
        return credited * tariff.tier2_price_cad

    # "market" : chaque kWh exporté valorisé au prix horaire du marché
    prices = np.asarray(tariff.export_price_24h, dtype=float)
    hours = np.asarray(export_kwh.index.hour)
    return float((export_kwh.values * prices[hours]).sum())


# ─── Résultat ─────────────────────────────────────────────────────────────────

class EconomicsResult:
    """Sorties de l'analyse économique."""

    def __init__(self, capital_cad, annual_savings_cad, bill_with_cad, bill_without_cad,
                 import_cost_cad, export_revenue_cad, fixed_cost_cad,
                 simple_payback_years, npv_cad, roi_pct,
                 cumulative_cashflow_cad, project_years, export_mode):
        self.capital_cad = capital_cad
        self.annual_savings_cad = annual_savings_cad
        self.bill_with_cad = bill_with_cad
        self.bill_without_cad = bill_without_cad
        self.import_cost_cad = import_cost_cad
        self.export_revenue_cad = export_revenue_cad
        self.fixed_cost_cad = fixed_cost_cad
        self.simple_payback_years = simple_payback_years
        self.npv_cad = npv_cad
        self.roi_pct = roi_pct
        self.cumulative_cashflow_cad = cumulative_cashflow_cad
        self.project_years = project_years
        self.export_mode = export_mode

    def summary(self) -> str:
        mode = "mesurage net" if self.export_mode == "net_metering" else "prix du marché"
        pb = (f"{self.simple_payback_years:.1f} ans"
              if np.isfinite(self.simple_payback_years) else "jamais (économies ≤ 0)")
        sep = "─" * 55
        lines = [
            sep,
            "  Analyse économique",
            sep,
            f"  Coût d'installation   : {self.capital_cad:>11,.0f} $",
            sep,
            f"  Facture SANS système  : {self.bill_without_cad:>11,.0f} $/an",
            f"  Facture AVEC système  : {self.bill_with_cad:>11,.0f} $/an",
            f"     · achat réseau     : {self.import_cost_cad:>11,.0f} $/an",
            f"     · revente surplus  : {self.export_revenue_cad:>11,.0f} $/an  ({mode})",
            f"     · redevance fixe   : {self.fixed_cost_cad:>11,.0f} $/an",
            sep,
            f"  Économies annuelles   : {self.annual_savings_cad:>11,.0f} $/an",
            f"  Retour sur invest.    : {pb:>15}",
            f"  VAN sur {self.project_years} ans       : {self.npv_cad:>11,.0f} $",
            f"  Rendement (VAN/coût)  : {self.roi_pct:>10,.0f} %",
            sep,
        ]
        return "\n".join(lines)


# ─── Calcul principal ─────────────────────────────────────────────────────────

def compute_economics(result, tariff: TariffConfig = None,
                      costs: CostConfig = None,
                      economics: EconomicsConfig = None) -> EconomicsResult:
    """
    Calcule l'analyse économique à partir d'un SiteResult.

    Args:
        result    : SiteResult (issu de run_site)
        tariff    : TariffConfig (défaut : result.config.tariff)
        costs     : CostConfig   (défaut : result.config.costs)
        economics : EconomicsConfig (défaut : result.config.economics)

    Returns:
        EconomicsResult
    """
    cfg = result.config
    tariff = tariff or cfg.tariff
    costs = costs or cfg.costs
    economics = economics or cfg.economics

    h = result.hourly
    import_kwh = h["import_kwh"]
    export_kwh = h["export_kwh"]
    consumption_kwh = h["consumption_kwh"]
    n_days = import_kwh.index.normalize().nunique()
    total_import = float(import_kwh.sum())

    # ── Facture AVEC système ──────────────────────────────────────────────────
    import_cost = _tiered_import_cost(import_kwh, tariff)
    export_rev = _export_revenue(export_kwh, total_import, tariff)
    fixed_cost = tariff.daily_charge_cad * n_days
    bill_with = import_cost + fixed_cost - export_rev

    # ── Facture SANS système (toute la conso est importée) ────────────────────
    baseline_import_cost = _tiered_import_cost(consumption_kwh, tariff)
    bill_without = baseline_import_cost + fixed_cost

    annual_savings = bill_without - bill_with

    # ── Coût d'installation ───────────────────────────────────────────────────
    solar_kwp = (cfg.solar.area_m2 * cfg.solar.efficiency_pct / 100) if cfg.solar.enabled else 0.0
    battery_kwh = cfg.battery.capacity_kwh if cfg.battery.enabled else 0.0
    wind_kw = cfg.wind.rated_kw if cfg.wind.enabled else 0.0
    capital = (solar_kwp * costs.solar_cad_per_kw
               + battery_kwh * costs.battery_cad_per_kwh
               + wind_kw * costs.wind_cad_per_kw
               + costs.fixed_cad)

    # ── Payback simple ────────────────────────────────────────────────────────
    payback = capital / annual_savings if annual_savings > 0 else float("inf")

    # ── VAN + flux de trésorerie cumulé ───────────────────────────────────────
    npv = -capital
    cum = -capital
    cumulative = []
    for t in range(1, economics.project_years + 1):
        degr = (1 - economics.solar_degradation) ** (t - 1)
        escal = (1 + economics.price_escalation) ** (t - 1)
        year_savings = annual_savings * degr * escal

        replace = 0.0
        if (battery_kwh > 0 and economics.battery_life_years > 0
                and t % economics.battery_life_years == 0
                and (economics.project_years - t) >= 3):
            replace = battery_kwh * costs.battery_cad_per_kwh

        net_year = year_savings - replace
        npv += net_year / (1 + economics.discount_rate) ** t
        cum += net_year
        cumulative.append(cum)

    roi = (npv / capital * 100) if capital > 0 else 0.0

    return EconomicsResult(
        capital_cad=capital, annual_savings_cad=annual_savings,
        bill_with_cad=bill_with, bill_without_cad=bill_without,
        import_cost_cad=import_cost, export_revenue_cad=export_rev,
        fixed_cost_cad=fixed_cost, simple_payback_years=payback,
        npv_cad=npv, roi_pct=roi, cumulative_cashflow_cad=cumulative,
        project_years=economics.project_years, export_mode=tariff.export_mode,
    )
