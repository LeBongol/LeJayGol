"""
Modèles de production d'énergie.

- Solaire : irradiance → puissance (W) avec correction angulaire, thermique, pertes système
- Éolien  : vitesse vent → puissance (W) via courbe cubique + correction hauteur de mât
"""
import numpy as np
import pandas as pd
from .config import SolarConfig, WindConfig


# ─── Modèle Solaire ───────────────────────────────────────────────────────────

def irradiance_on_tilted_surface(
    ghi: np.ndarray,
    day_of_year: np.ndarray,
    hour: np.ndarray,
    lat_deg: float,
    tilt_deg: float,
    azimuth_deg: float,
) -> np.ndarray:
    """
    Convertit le GHI (irradiance globale horizontale) en irradiance sur surface inclinée
    via le modèle isotropique de Liu & Jordan.

    La correction d'azimut applique un facteur cosinus approximatif basé sur l'angle
    entre le soleil et la normale au panneau. Bonne précision pour estimation annuelle.

    Args:
        ghi         : irradiance globale horizontale (W/m²), array
        day_of_year : jour de l'année (1–365), array
        hour        : heure UTC-locale (0–23), array
        lat_deg     : latitude du site (degrés)
        tilt_deg    : inclinaison du panneau (0=horizontal, 90=vertical)
        azimuth_deg : orientation (0=Nord, 90=Est, 180=Sud, 270=Ouest)

    Returns:
        poa_irradiance : irradiance sur plan incliné (W/m²), array ≥ 0
    """
    lat = np.radians(lat_deg)
    tilt = np.radians(tilt_deg)
    az_panel = np.radians(azimuth_deg - 180)  # déviation par rapport au Sud

    # Déclinaison solaire (équation de Spencer)
    B = np.radians(360 / 365 * (day_of_year - 81))
    declination = np.radians(23.45 * np.sin(B))

    # Angle horaire solaire (15°/heure, midi solaire = 0)
    hour_angle = np.radians(15 * (hour - 12))

    # Angle zénithal solaire
    cos_zenith = (
        np.sin(lat) * np.sin(declination)
        + np.cos(lat) * np.cos(declination) * np.cos(hour_angle)
    )
    cos_zenith = np.clip(cos_zenith, 0, 1)

    # Angle d'incidence sur surface inclinée
    cos_incidence = (
        np.sin(declination) * np.sin(lat) * np.cos(tilt)
        - np.sin(declination) * np.cos(lat) * np.sin(tilt) * np.cos(az_panel)
        + np.cos(declination) * np.cos(lat) * np.cos(tilt) * np.cos(hour_angle)
        + np.cos(declination) * np.sin(lat) * np.sin(tilt) * np.cos(az_panel) * np.cos(hour_angle)
        + np.cos(declination) * np.sin(tilt) * np.sin(az_panel) * np.sin(hour_angle)
    )
    cos_incidence = np.clip(cos_incidence, 0, 1)

    # Décomposition GHI → DNI + diffus (modèle Erbs)
    with np.errstate(divide='ignore', invalid='ignore'):
        Kt = np.where(cos_zenith > 0.01, ghi / (1361 * cos_zenith), 0)
        Kt = np.clip(Kt, 0, 1)

    # Fraction diffuse (corrélation Erbs)
    diffuse_frac = np.where(
        Kt <= 0.22, 1.0 - 0.09 * Kt,
        np.where(Kt <= 0.80, 0.9511 - 0.1604 * Kt + 4.388 * Kt**2 - 16.638 * Kt**3 + 12.336 * Kt**4,
                 0.165)
    )
    diffuse = np.clip(diffuse_frac * ghi, 0, None)
    beam = np.clip(ghi - diffuse, 0, None)

    # POA = beam sur plan incliné + diffus isotropique + albédo sol (0.2 typique neige/herbe)
    albedo = 0.2
    with np.errstate(invalid='ignore'):
        poa_beam = np.where(cos_zenith > 0.01, beam * cos_incidence / cos_zenith, 0)
    poa_diffuse = diffuse * (1 + np.cos(tilt)) / 2
    poa_ground = ghi * albedo * (1 - np.cos(tilt)) / 2

    return np.clip(poa_beam + poa_diffuse + poa_ground, 0, None)


def compute_solar(
    df: pd.DataFrame,
    cfg: SolarConfig,
    lat_deg: float,
):
    """
    Calcule la production solaire AC heure par heure (W) ET la ventilation
    annuelle des pertes par étage (kWh), pour le schéma unifilaire.

    Chaîne : POA → DC (rendement module × thermique) → pertes DC (salissure,
    câblage) → onduleur DC→AC → écrêtage au calibre AC.

    Returns:
        (Series puissance AC en W, dict des énergies/pertes annuelles en kWh)
    """
    idx = df.index
    if not cfg.enabled:
        zero = pd.Series(0.0, index=idx, name="solar_w")
        flows = {k: 0.0 for k in (
            "poa_kwh", "dc_gross_kwh", "dc_kwh", "ac_kwh", "ac_final_kwh",
            "dc_loss_kwh", "inverter_loss_kwh", "clip_loss_kwh")}
        return zero, flows

    ghi = df["shortwave_radiation"].values
    temp = df["temperature_2m"].values
    doy = df["day_of_year"].values
    hour = df["hour"].values

    # Irradiance sur plan incliné
    poa = irradiance_on_tilted_surface(
        ghi, doy, hour, lat_deg, cfg.tilt_deg, cfg.azimuth_deg
    )

    # Correction thermique : cellule ≈ 30°C au-dessus de l'ambiant sous 1000 W/m²
    cell_temp = temp + (poa / 1000) * 30
    temp_correction = np.clip(1 + cfg.temp_coeff * (cell_temp - 25), 0.5, 1.2)

    # Étage DC : POA × surface × rendement module × correction thermique
    dc_gross = poa * cfg.area_m2 * (cfg.efficiency_pct / 100) * temp_correction
    # Pertes DC (salissure/neige/mismatch + câblage)
    dc = dc_gross * (1 - cfg.soiling_loss_pct / 100) * (1 - cfg.dc_wiring_loss_pct / 100)
    # Onduleur DC→AC
    ac = dc * (cfg.inverter_eff_pct / 100)
    # Écrêtage au calibre AC de l'onduleur (0 = illimité)
    if cfg.inverter_ac_kw and cfg.inverter_ac_kw > 0:
        ac_final = np.minimum(ac, cfg.inverter_ac_kw * 1000)
    else:
        ac_final = ac
    ac_final = np.clip(ac_final, 0, None)

    k = 1 / 1000.0  # W·h → kWh (intervalle 1 h)
    flows = {
        "poa_kwh":           float((poa * cfg.area_m2 * k).sum()),
        "dc_gross_kwh":      float((dc_gross * k).sum()),
        "dc_kwh":            float((dc * k).sum()),
        "ac_kwh":            float((ac * k).sum()),
        "ac_final_kwh":      float((ac_final * k).sum()),
        "dc_loss_kwh":       float(((dc_gross - dc) * k).sum()),
        "inverter_loss_kwh": float(((dc - ac) * k).sum()),
        "clip_loss_kwh":     float(((ac - ac_final) * k).sum()),
    }
    return pd.Series(ac_final, index=idx, name="solar_w"), flows


def compute_solar_production(
    df: pd.DataFrame,
    cfg: SolarConfig,
    lat_deg: float,
) -> pd.Series:
    """Production solaire AC seule (W) — enveloppe de compute_solar."""
    return compute_solar(df, cfg, lat_deg)[0]


# ─── Modèle Éolien ────────────────────────────────────────────────────────────

def adjust_wind_height(
    wind_10m: np.ndarray,
    hub_height: float,
    shear_exp: float = 0.14,
    ref_height: float = 10.0,
) -> np.ndarray:
    """
    Correction de la vitesse du vent pour la hauteur du mât (loi de puissance).

    V(h) = V(href) * (h / href)^alpha
    alpha = 0.14 (surface dégagée, standard IEC)
    """
    if hub_height == ref_height:
        return wind_10m
    factor = (hub_height / ref_height) ** shear_exp
    return wind_10m * factor


def wind_power_curve(
    wind_speed: np.ndarray,
    rated_kw: float,
    cutin: float,
    cutout: float,
    rated: float,
) -> np.ndarray:
    """
    Courbe de puissance cubique normalisée.

    P = 0                           si v < cut-in
    P = P_nom × ((v-cutin)/(rated-cutin))³  si cut-in ≤ v < rated
    P = P_nom                       si rated ≤ v < cut-out
    P = 0                           si v ≥ cut-out
    """
    rated_w = rated_kw * 1000
    power = np.zeros_like(wind_speed, dtype=float)

    in_region = (wind_speed >= cutin) & (wind_speed < rated)
    at_rated = (wind_speed >= rated) & (wind_speed < cutout)

    ratio = np.where(in_region, (wind_speed - cutin) / (rated - cutin), 0)
    power = np.where(in_region, rated_w * np.clip(ratio, 0, 1) ** 3, power)
    power = np.where(at_rated, rated_w, power)

    return power


def compute_wind_production(
    df: pd.DataFrame,
    cfg: WindConfig,
) -> pd.Series:
    """
    Calcule la production éolienne heure par heure (W).

    Args:
        df  : DataFrame météo (colonne: windspeed_10m)
        cfg : WindConfig

    Returns:
        Series de puissance éolienne (W), index aligné sur df
    """
    if not cfg.enabled:
        return pd.Series(0.0, index=df.index)

    wind_hub = adjust_wind_height(
        df["windspeed_10m"].values,
        hub_height=cfg.hub_height_m,
        shear_exp=cfg.wind_shear_exp,
    )

    power_w = wind_power_curve(
        wind_hub,
        rated_kw=cfg.rated_kw,
        cutin=cfg.cutin_speed_ms,
        cutout=cfg.cutout_speed_ms,
        rated=cfg.rated_speed_ms,
    )

    return pd.Series(power_w, index=df.index, name="wind_w")