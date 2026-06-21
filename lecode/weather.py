"""
Fetch des données météo horaires depuis Open-Meteo (gratuit, sans clé API).
Retourne un DataFrame pandas avec 8760 lignes (une par heure).

Colonnes retournées :
  - datetime          : horodatage (timezone America/Toronto)
  - shortwave_radiation : irradiance globale horizontale (W/m²)
  - temperature_2m    : température de l'air à 2m (°C)
  - windspeed_10m     : vitesse du vent à 10m (m/s)
  - month, hour       : colonnes dérivées (int)
"""
import requests
import pandas as pd


OPEN_METEO_URL = "https://archive-api.open-meteo.com/v1/archive"


def fetch_weather(lat: float, lon: float, year: int) -> pd.DataFrame:
    """
    Télécharge les données météo horaires pour une année complète.

    Args:
        lat: Latitude du site
        lon: Longitude du site
        year: Année (ex: 2023). Open-Meteo historique disponible depuis ~1940.

    Returns:
        DataFrame avec colonnes météo horaires (8760 ou 8784 lignes selon année bissextile)

    Raises:
        requests.HTTPError: Si l'API retourne une erreur
        KeyError: Si les colonnes attendues sont absentes
    """
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": f"{year}-01-01",
        "end_date": f"{year}-12-31",
        "hourly": "shortwave_radiation,temperature_2m,windspeed_10m",
        "timezone": "auto",
        "wind_speed_unit": "ms",
    }

    print(f"  → Fetch Open-Meteo ({lat:.4f}, {lon:.4f}), année {year}...")
    resp = requests.get(OPEN_METEO_URL, params=params, timeout=30)
    resp.raise_for_status()

    data = resp.json()

    if "hourly" not in data:
        raise KeyError(f"Réponse inattendue de l'API: {list(data.keys())}")

    df = pd.DataFrame(data["hourly"])
    df["datetime"] = pd.to_datetime(df["time"])
    df = df.drop(columns=["time"])

    # Colonnes utilitaires
    df["month"] = df["datetime"].dt.month   # 1–12
    df["hour"] = df["datetime"].dt.hour     # 0–23
    df["day_of_year"] = df["datetime"].dt.dayofyear

    # Nettoyage : remplir les NaN par interpolation linéaire
    for col in ["shortwave_radiation", "temperature_2m", "windspeed_10m"]:
        df[col] = df[col].interpolate(method="linear").fillna(0).clip(lower=0)

    print(f"  ✓ {len(df)} heures chargées "
          f"(irr. moy: {df['shortwave_radiation'].mean():.0f} W/m², "
          f"vent moy: {df['windspeed_10m'].mean():.1f} m/s)")

    return df


def fetch_weather_multiple(sites: list[dict], year: int) -> dict[str, pd.DataFrame]:
    """
    Télécharge les données météo pour plusieurs sites en une passe.

    Args:
        sites: liste de dicts avec clés 'key', 'lat', 'lon', 'name'
        year: année de référence

    Returns:
        dict {site_key: DataFrame}
    """
    results = {}
    for site in sites:
        print(f"\n[{site['name']}]")
        results[site["key"]] = fetch_weather(site["lat"], site["lon"], year)
    return results