"""
Ventilation de l'énergie annuelle à travers l'installation, pour le schéma
unifilaire (Phase 2) : combien d'énergie transite à chaque nœud et combien se
perd à chaque étage (kWh/an).
"""


def energy_flows(result) -> dict:
    """Retourne un dict des énergies et pertes annuelles (kWh) à partir d'un SiteResult."""
    h = result.hourly
    sf = result.solar_flows or {}
    charged = float(h["charged_kwh"].sum())
    discharged = float(h["discharged_kwh"].sum())

    return {
        # ── Sources (sortie AC) ──
        "solar_ac_kwh":            result.annual_solar_kwh,
        "wind_ac_kwh":             result.annual_wind_kwh,
        "production_kwh":          result.annual_total_kwh,
        # ── Solaire détaillé (étages) ──
        "solar_poa_kwh":           sf.get("poa_kwh", 0.0),
        "solar_dc_gross_kwh":      sf.get("dc_gross_kwh", 0.0),
        "solar_dc_loss_kwh":       sf.get("dc_loss_kwh", 0.0),
        "solar_inverter_loss_kwh": sf.get("inverter_loss_kwh", 0.0),
        "solar_clip_loss_kwh":     sf.get("clip_loss_kwh", 0.0),
        # ── Batterie ──
        "battery_charged_kwh":     charged,
        "battery_discharged_kwh":  discharged,
        "battery_loss_kwh":        max(charged - discharged, 0.0),
        # ── Maison / réseau ──
        "consumption_kwh":         result.annual_consumption_kwh,
        "import_kwh":              result.annual_import_kwh,
        "export_kwh":              result.annual_export_kwh,
        "house_from_system_kwh":   result.annual_consumption_kwh - result.annual_import_kwh,
    }
