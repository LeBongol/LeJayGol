"""
Construction d'un SiteConfig à partir des widgets de la barre latérale.
C'est le seul endroit qui traduit les réglages de l'interface en config moteur.
"""
import streamlit as st

from lecode import (
    SiteConfig, SolarConfig, WindConfig, BatteryConfig,
    ConsumptionConfig, TariffConfig, CostConfig, LOCATIONS,
)
from app.cache import cached_geocode


def _location_inputs(sb) -> dict:
    """Renvoie des kwargs SiteConfig : soit location_key, soit lat/lon/site_name."""
    mode = sb.radio(
        "Emplacement",
        ["Préréglage (Québec)", "Rechercher une ville (monde)", "Coordonnées (lat/lon)"],
    )

    if mode == "Préréglage (Québec)":
        keys = list(LOCATIONS.keys())
        loc = sb.selectbox("Ville", keys, index=keys.index("gatineau"),
                           format_func=lambda k: LOCATIONS[k]["name"])
        return {"location_key": loc}

    if mode == "Rechercher une ville (monde)":
        query = sb.text_input("Ville (n'importe où dans le monde)", value="Gatineau")
        results = cached_geocode(query)
        if results:
            i = sb.selectbox("Résultat", range(len(results)),
                             format_func=lambda i: results[i]["label"])
            r = results[i]
            sb.caption(f"→ {r['lat']:.3f}, {r['lon']:.3f}")
            return {"lat": float(r["lat"]), "lon": float(r["lon"]), "site_name": r["label"]}
        sb.warning("Aucun résultat — précise le nom de la ville.")
        return {"location_key": "gatineau"}

    # Coordonnées manuelles
    lat = sb.number_input("Latitude", -90.0, 90.0, 45.4765, format="%.4f")
    lon = sb.number_input("Longitude", -180.0, 180.0, -75.7013, format="%.4f")
    name = sb.text_input("Nom du site", "Site personnalisé")
    return {"lat": float(lat), "lon": float(lon), "site_name": name}


def sidebar_config() -> SiteConfig:
    """Affiche les contrôles dans la sidebar et renvoie le SiteConfig correspondant."""
    sb = st.sidebar
    sb.header("⚙️ Configuration du site")

    loc_kwargs = _location_inputs(sb)
    year = sb.number_input("Année météo", min_value=2000, max_value=2024, value=2023, step=1)

    # ── Solaire ───────────────────────────────────────────────────────────────
    with sb.expander("☀️ Solaire", expanded=True):
        s_on = st.checkbox("Activer le solaire", value=True)
        area = st.slider("Surface (m²)", 0.0, 100.0, 30.0, 1.0)
        eff = st.slider("Efficacité module (%)", 10.0, 24.0, 20.0, 0.5)
        tilt = st.slider("Inclinaison (°)", 0.0, 90.0, 40.0, 1.0)
        azimuth = st.slider("Azimut (° — 0=Nord, 180=Sud, 270=Ouest)", 0.0, 360.0, 180.0, 5.0)
        soil = st.slider("Pertes salissure/neige (%)", 0.0, 20.0, 5.0, 0.5)
        inv_eff = st.slider("Rendement onduleur (%)", 90.0, 99.0, 96.0, 0.5)
        solar = SolarConfig(area_m2=area, efficiency_pct=eff, tilt_deg=tilt, azimuth_deg=azimuth,
                            soiling_loss_pct=soil, inverter_eff_pct=inv_eff, enabled=s_on)

    # ── Éolienne ──────────────────────────────────────────────────────────────
    with sb.expander("🌬️ Éolienne"):
        w_on = st.checkbox("Activer l'éolienne", value=False)
        rated = st.slider("Puissance nominale (kW)", 0.0, 20.0, 5.0, 0.5)
        hub = st.slider("Hauteur du mât (m)", 6.0, 40.0, 20.0, 1.0)
        wind = WindConfig(rated_kw=rated, hub_height_m=hub, enabled=w_on)

    # ── Batterie ──────────────────────────────────────────────────────────────
    with sb.expander("🔋 Batterie", expanded=True):
        b_on = st.checkbox("Activer la batterie", value=True)
        cap = st.slider("Capacité (kWh)", 0.0, 60.0, 20.0, 1.0)
        power = st.slider("Puissance max (kW)", 0.0, 20.0, 5.0, 0.5)
        dod = st.slider("Profondeur de décharge (%)", 50.0, 100.0, 80.0, 5.0)
        rt = st.slider("Rendement aller-retour (%)", 80.0, 98.0, 92.0, 1.0)
        battery = BatteryConfig(capacity_kwh=cap, dod_pct=dod, roundtrip_eff_pct=rt,
                                max_power_kw=power, enabled=b_on)

    # ── Consommation ──────────────────────────────────────────────────────────
    with sb.expander("🏠 Consommation"):
        annual = st.number_input("Consommation annuelle visée (kWh/an)",
                                 min_value=2000, max_value=50000, value=12000, step=500)
        consumption = ConsumptionConfig()
        base = consumption.annual_kwh_estimate  # à l'échelle 1
        consumption.annual_scale = (annual / base) if base else 1.0

    # ── Tarifs & coûts ────────────────────────────────────────────────────────
    with sb.expander("💲 Tarifs & coûts"):
        export_mode = st.radio(
            "Revente du surplus", ["market", "net_metering"],
            format_func=lambda m: "Prix du marché" if m == "market" else "Mesurage net",
        )
        tariff = TariffConfig(export_mode=export_mode)
        costs = CostConfig()

    return SiteConfig(
        year=int(year), solar=solar, wind=wind, battery=battery,
        consumption=consumption, tariff=tariff, costs=costs, **loc_kwargs,
    )
