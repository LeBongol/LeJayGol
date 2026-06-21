"""
Construction d'un SiteConfig à partir des widgets de la barre latérale, avec
sauvegarde / chargement de scénarios (presets JSON dans scenarios/).

Chaque contrôle a une clé stable dans st.session_state ; charger un scénario
écrit ces clés via un callback (avant le rendu des widgets), donc l'interface
se met à jour avec les valeurs du scénario.
"""
import os
import glob

import streamlit as st

from lecode import (
    SiteConfig, SolarConfig, WindConfig, BatteryConfig,
    ConsumptionConfig, TariffConfig, CostConfig, LOCATIONS,
    load_json, save_json,
)
from app.cache import cached_geocode

SCENARIOS_DIR = "scenarios"
MODE_PRESET = "Préréglage (Québec)"
MODE_CITY = "Rechercher une ville (monde)"
MODE_COORDS = "Coordonnées (lat/lon)"

# Valeurs par défaut de chaque contrôle (clé → valeur)
_DEFAULTS = {
    "loc_mode": MODE_PRESET, "loc_preset": "gatineau", "loc_city": "Gatineau",
    "loc_lat": 45.4765, "loc_lon": -75.7013, "loc_name": "Site personnalisé",
    "year": 2023,
    "s_on": True, "area": 30.0, "eff": 20.0, "tilt": 40.0, "azimuth": 180.0,
    "soil": 5.0, "inv_eff": 96.0,
    "w_on": False, "rated": 5.0, "hub": 20.0,
    "b_on": True, "cap": 20.0, "power": 5.0, "dod": 80.0, "rt": 92.0,
    "cons_annual": 12000, "export_mode": "market",
}


def _init_defaults():
    for k, v in _DEFAULTS.items():
        st.session_state.setdefault(k, v)


def _apply_config(cfg: SiteConfig):
    """Écrit les valeurs d'un SiteConfig dans session_state (callback de chargement)."""
    st.session_state.year = int(cfg.year)
    # Emplacement
    if cfg.lat is not None and cfg.lon is not None:
        st.session_state.loc_mode = MODE_COORDS
        st.session_state.loc_lat = float(cfg.lat)
        st.session_state.loc_lon = float(cfg.lon)
        st.session_state.loc_name = cfg.site_name or "Site personnalisé"
    else:
        st.session_state.loc_mode = MODE_PRESET
        st.session_state.loc_preset = cfg.location_key
    # Solaire
    st.session_state.s_on = bool(cfg.solar.enabled)
    st.session_state.area = float(cfg.solar.area_m2)
    st.session_state.eff = float(cfg.solar.efficiency_pct)
    st.session_state.tilt = float(cfg.solar.tilt_deg)
    st.session_state.azimuth = float(cfg.solar.azimuth_deg)
    st.session_state.soil = float(cfg.solar.soiling_loss_pct)
    st.session_state.inv_eff = float(cfg.solar.inverter_eff_pct)
    # Éolien
    st.session_state.w_on = bool(cfg.wind.enabled)
    st.session_state.rated = float(cfg.wind.rated_kw)
    st.session_state.hub = float(cfg.wind.hub_height_m)
    # Batterie
    st.session_state.b_on = bool(cfg.battery.enabled)
    st.session_state.cap = float(cfg.battery.capacity_kwh)
    st.session_state.power = float(cfg.battery.max_power_kw)
    st.session_state.dod = float(cfg.battery.dod_pct)
    st.session_state.rt = float(cfg.battery.roundtrip_eff_pct)
    # Consommation / tarif
    st.session_state.cons_annual = int(round(cfg.consumption.annual_kwh_estimate))
    st.session_state.export_mode = cfg.tariff.export_mode


def _load_callback(path):
    _apply_config(load_json(path))


def _scenario_load_ui(sb):
    with sb.expander("📂 Charger un scénario"):
        files = sorted(glob.glob(os.path.join(SCENARIOS_DIR, "*.json")))
        if files:
            names = [os.path.basename(f) for f in files]
            sel = st.selectbox("Scénario", names, key="load_sel")
            st.button("Charger", on_click=_load_callback,
                      args=(os.path.join(SCENARIOS_DIR, sel),))
        else:
            st.caption("Aucun scénario sauvegardé pour l'instant.")


def _scenario_save_ui(sb, config: SiteConfig):
    with sb.expander("💾 Sauvegarder le scénario"):
        name = st.text_input("Nom du fichier", value="mon_scenario")
        if st.button("Sauver dans scenarios/"):
            os.makedirs(SCENARIOS_DIR, exist_ok=True)
            safe = (name.strip().replace(" ", "_") or "scenario")
            if not safe.endswith(".json"):
                safe += ".json"
            save_json(config, os.path.join(SCENARIOS_DIR, safe))
            st.success(f"Sauvegardé : {SCENARIOS_DIR}/{safe}")


def _location_inputs(sb) -> dict:
    mode = sb.radio("Emplacement", [MODE_PRESET, MODE_CITY, MODE_COORDS], key="loc_mode")

    if mode == MODE_PRESET:
        keys = list(LOCATIONS)
        loc = sb.selectbox("Ville", keys, key="loc_preset",
                           format_func=lambda k: LOCATIONS[k]["name"])
        return {"location_key": loc}

    if mode == MODE_CITY:
        query = sb.text_input("Ville (n'importe où dans le monde)", key="loc_city")
        results = cached_geocode(query)
        if results:
            i = sb.selectbox("Résultat", range(len(results)), key="loc_geo",
                             format_func=lambda i: results[i]["label"])
            r = results[min(i, len(results) - 1)]
            sb.caption(f"→ {r['lat']:.3f}, {r['lon']:.3f}")
            return {"lat": float(r["lat"]), "lon": float(r["lon"]), "site_name": r["label"]}
        sb.warning("Aucun résultat — précise le nom de la ville.")
        return {"location_key": "gatineau"}

    lat = sb.number_input("Latitude", -90.0, 90.0, key="loc_lat", format="%.4f")
    lon = sb.number_input("Longitude", -180.0, 180.0, key="loc_lon", format="%.4f")
    name = sb.text_input("Nom du site", key="loc_name")
    return {"lat": float(lat), "lon": float(lon), "site_name": name}


def sidebar_config() -> SiteConfig:
    """Affiche les contrôles dans la sidebar et renvoie le SiteConfig correspondant."""
    sb = st.sidebar
    _init_defaults()
    _scenario_load_ui(sb)

    sb.header("⚙️ Configuration du site")
    loc_kwargs = _location_inputs(sb)
    sb.number_input("Année météo", min_value=2000, max_value=2024, step=1, key="year")

    with sb.expander("☀️ Solaire", expanded=True):
        s_on = st.checkbox("Activer le solaire", key="s_on")
        area = st.slider("Surface (m²)", 0.0, 100.0, step=1.0, key="area")
        eff = st.slider("Efficacité module (%)", 10.0, 24.0, step=0.5, key="eff")
        tilt = st.slider("Inclinaison (°)", 0.0, 90.0, step=1.0, key="tilt")
        azimuth = st.slider("Azimut (° — 0=Nord, 180=Sud, 270=Ouest)", 0.0, 360.0, step=5.0, key="azimuth")
        soil = st.slider("Pertes salissure/neige (%)", 0.0, 20.0, step=0.5, key="soil")
        inv_eff = st.slider("Rendement onduleur (%)", 90.0, 99.0, step=0.5, key="inv_eff")
        solar = SolarConfig(area_m2=area, efficiency_pct=eff, tilt_deg=tilt, azimuth_deg=azimuth,
                            soiling_loss_pct=soil, inverter_eff_pct=inv_eff, enabled=s_on)

    with sb.expander("🌬️ Éolienne"):
        w_on = st.checkbox("Activer l'éolienne", key="w_on")
        rated = st.slider("Puissance nominale (kW)", 0.0, 20.0, step=0.5, key="rated")
        hub = st.slider("Hauteur du mât (m)", 6.0, 40.0, step=1.0, key="hub")
        wind = WindConfig(rated_kw=rated, hub_height_m=hub, enabled=w_on)

    with sb.expander("🔋 Batterie", expanded=True):
        b_on = st.checkbox("Activer la batterie", key="b_on")
        cap = st.slider("Capacité (kWh)", 0.0, 60.0, step=1.0, key="cap")
        power = st.slider("Puissance max (kW)", 0.0, 20.0, step=0.5, key="power")
        dod = st.slider("Profondeur de décharge (%)", 50.0, 100.0, step=5.0, key="dod")
        rt = st.slider("Rendement aller-retour (%)", 80.0, 98.0, step=1.0, key="rt")
        battery = BatteryConfig(capacity_kwh=cap, dod_pct=dod, roundtrip_eff_pct=rt,
                                max_power_kw=power, enabled=b_on)

    with sb.expander("🏠 Consommation"):
        annual = st.number_input("Consommation annuelle visée (kWh/an)",
                                 min_value=2000, max_value=50000, step=500, key="cons_annual")
        consumption = ConsumptionConfig()
        base = consumption.annual_kwh_estimate
        consumption.annual_scale = (annual / base) if base else 1.0

    with sb.expander("💲 Tarifs & coûts"):
        export_mode = st.radio("Revente du surplus", ["market", "net_metering"], key="export_mode",
                               format_func=lambda m: "Prix du marché" if m == "market" else "Mesurage net")
        tariff = TariffConfig(export_mode=export_mode)
        costs = CostConfig()

    config = SiteConfig(year=int(st.session_state.year), solar=solar, wind=wind, battery=battery,
                        consumption=consumption, tariff=tariff, costs=costs, **loc_kwargs)

    _scenario_save_ui(sb, config)
    return config
