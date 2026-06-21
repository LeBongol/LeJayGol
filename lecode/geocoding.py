"""
Géocodage : transforme un nom de ville (n'importe où dans le monde) en
coordonnées, via l'API gratuite d'Open-Meteo (sans clé).
"""
import requests

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"


def geocode(name: str, count: int = 5, language: str = "fr") -> list[dict]:
    """
    Recherche des lieux par nom.

    Returns:
        Liste de dicts {name, lat, lon, country, admin1, label}.
        Liste vide si rien trouvé ou nom vide.
    """
    if not name or not name.strip():
        return []

    resp = requests.get(
        GEOCODE_URL,
        params={"name": name.strip(), "count": count, "language": language, "format": "json"},
        timeout=15,
    )
    resp.raise_for_status()
    results = resp.json().get("results") or []

    out = []
    for r in results:
        parts = [r.get("name"), r.get("admin1"), r.get("country")]
        out.append({
            "name": r.get("name"),
            "lat": r.get("latitude"),
            "lon": r.get("longitude"),
            "country": r.get("country", ""),
            "admin1": r.get("admin1", ""),
            "label": ", ".join(p for p in parts if p),
        })
    return out
