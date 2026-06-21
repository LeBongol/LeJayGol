"""
Couche de cache pour l'interface : la météo n'est téléchargée qu'une fois par
(latitude, longitude, année), et le géocodage par requête. Changer un panneau
ou une batterie ne relance donc aucun appel réseau.
"""
import streamlit as st

from lecode import run_site, compute_economics
from lecode.weather import fetch_weather
from lecode.geocoding import geocode


@st.cache_data(show_spinner=False)
def get_weather(lat: float, lon: float, year: int):
    """Télécharge (et met en cache) la météo horaire d'une année pour un site."""
    return fetch_weather(lat, lon, year)


@st.cache_data(show_spinner=False)
def cached_geocode(name: str):
    """Géocodage en cache (renvoie [] en cas d'erreur réseau)."""
    try:
        return geocode(name)
    except Exception:
        return []


def run_cached(config):
    """
    Lance une simulation complète en réutilisant la météo en cache.

    Returns:
        (SiteResult, EconomicsResult)
    """
    lat, lon = config.get_coords()
    weather_df = get_weather(round(lat, 4), round(lon, 4), int(config.year))
    result = run_site(config, weather_df=weather_df)
    econ = compute_economics(result)
    return result, econ
