"""
Simulation du système de stockage (batterie) sur le bilan production / consommation.

À chaque heure on calcule le bilan net = production − consommation :
  - surplus (net ≥ 0) : on charge la batterie, l'excédent est exporté au réseau ;
  - déficit (net < 0) : on décharge la batterie pour couvrir la consommation,
    le reste est importé du réseau.

La simulation est heure par heure, dans l'ordre chronologique.
"""
import numpy as np
import pandas as pd
from .config import BatteryConfig


def simulate_battery(
    production_w: pd.Series,
    consumption_kwh: pd.Series,
    cfg: BatteryConfig,
) -> pd.DataFrame:
    """
    Simule la batterie heure par heure sur le bilan production / consommation.

    Args:
        production_w    : puissance totale produite (W), heure par heure
        consumption_kwh : consommation de la maison (kWh), heure par heure
        cfg             : BatteryConfig

    Returns:
        DataFrame (index = celui de production_w) avec colonnes :
          - soc_kwh        : état de charge en fin d'heure (kWh)
          - soc_pct        : état de charge (%)
          - charged_kwh    : énergie entrée en batterie cette heure (kWh)
          - discharged_kwh : énergie sortie de batterie vers la maison (kWh)
          - import_kwh     : énergie importée du réseau (kWh)
          - export_kwh     : énergie exportée au réseau (kWh)
          - curtailed_kwh  : énergie perdue (batterie pleine ; ici 0, export illimité)
    """
    prod_kwh = production_w.values / 1000.0          # W → kWh (intervalle 1 h)
    cons_kwh = np.asarray(consumption_kwh, dtype=float)
    n = len(prod_kwh)
    net = prod_kwh - cons_kwh                         # > 0 surplus, < 0 déficit

    # ── Sans batterie (désactivée ou capacité nulle) : surplus exporté, déficit importé ──
    if not cfg.enabled or cfg.capacity_kwh <= 0:
        return pd.DataFrame({
            "soc_kwh":        np.zeros(n),
            "soc_pct":        np.zeros(n),
            "charged_kwh":    np.zeros(n),
            "discharged_kwh": np.zeros(n),
            "import_kwh":     np.clip(-net, 0, None),
            "export_kwh":     np.clip(net, 0, None),
            "curtailed_kwh":  np.zeros(n),
        }, index=production_w.index)

    cap_kwh  = cfg.capacity_kwh
    soc_min  = cap_kwh * (1 - cfg.dod_pct / 100)
    soc_max  = cap_kwh
    sqrt_eff = (cfg.roundtrip_eff_pct / 100) ** 0.5  # pertes réparties charge/décharge
    max_e    = cfg.max_power_kw if (cfg.max_power_kw and cfg.max_power_kw > 0) else float("inf")
    soc      = cap_kwh * (cfg.initial_soc_pct / 100)

    soc_arr        = np.empty(n)
    soc_pct_arr    = np.empty(n)
    charged_arr    = np.zeros(n)
    discharged_arr = np.zeros(n)
    import_arr     = np.zeros(n)
    export_arr     = np.zeros(n)
    curtailed_arr  = np.zeros(n)

    for i in range(n):
        balance = net[i]

        if balance >= 0:
            # Surplus → on charge la batterie, on exporte le reste
            room_in    = (soc_max - soc) / sqrt_eff      # énergie à fournir pour remplir
            charge_kwh = min(balance, room_in, max_e)
            soc       += charge_kwh * sqrt_eff
            charged_arr[i] = charge_kwh
            export_arr[i]  = balance - charge_kwh
        else:
            # Déficit → on décharge la batterie, on importe le reste
            need          = -balance
            avail_to_load = (soc - soc_min) * sqrt_eff   # énergie livrable à la maison
            discharge_kwh = min(need, avail_to_load, max_e)
            soc          -= discharge_kwh / sqrt_eff
            discharged_arr[i] = discharge_kwh
            import_arr[i]     = need - discharge_kwh

        soc = min(max(soc, soc_min), soc_max)
        soc_arr[i]     = soc
        soc_pct_arr[i] = soc / cap_kwh * 100

    return pd.DataFrame({
        "soc_kwh":        soc_arr,
        "soc_pct":        soc_pct_arr,
        "charged_kwh":    charged_arr,
        "discharged_kwh": discharged_arr,
        "import_kwh":     import_arr,
        "export_kwh":     export_arr,
        "curtailed_kwh":  curtailed_arr,
    }, index=production_w.index)
