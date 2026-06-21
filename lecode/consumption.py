"""
Profil de consommation électrique de la maison.

Deux profils journaliers de 24 valeurs horaires moyennes (kWh) :
  - semaine  (lundi → vendredi)
  - week-end (samedi, dimanche)  ← typiquement plus élevé

Un profil typique est fourni par défaut dans config.py ; un profil personnalisé
peut être importé depuis un CSV via load_consumption_csv().
"""
import numpy as np
import pandas as pd

from .config import ConsumptionConfig


def build_consumption_series(datetimes, cfg: ConsumptionConfig) -> pd.Series:
    """
    Construit la série de consommation horaire (kWh) sur toute la période.

    Pour chaque heure de l'année : on choisit le profil semaine ou week-end selon
    le jour, on prend la valeur de l'heure correspondante, puis on applique
    annual_scale.

    Args:
        datetimes : index temporel (DatetimeIndex ou array de timestamps)
        cfg       : ConsumptionConfig

    Returns:
        Series de consommation (kWh), index = datetimes
    """
    dt = pd.DatetimeIndex(datetimes)

    if not cfg.enabled:
        return pd.Series(0.0, index=dt, name="consumption_kwh")

    weekday = np.asarray(cfg.weekday_kwh, dtype=float)
    weekend = np.asarray(cfg.weekend_kwh, dtype=float)
    if weekday.shape != (24,) or weekend.shape != (24,):
        raise ValueError(
            "Les profils de consommation doivent contenir exactement 24 valeurs "
            f"horaires (reçu semaine={weekday.shape}, week-end={weekend.shape})."
        )

    is_weekend = np.asarray(dt.dayofweek) >= 5     # 5=samedi, 6=dimanche
    hours = np.asarray(dt.hour)
    base = np.where(is_weekend, weekend[hours], weekday[hours])

    return pd.Series(base * cfg.annual_scale, index=dt, name="consumption_kwh")


def load_consumption_csv(
    path: str,
    annual_scale: float = 1.0,
    enabled: bool = True,
) -> ConsumptionConfig:
    """
    Charge un profil de consommation personnalisé depuis un CSV.

    Format attendu (24 lignes de données + en-tête) :
        hour,weekday_kwh,weekend_kwh
        0,0.8,1.0
        1,0.7,0.9
        ...
        23,0.9,1.2

    Les lignes peuvent être dans n'importe quel ordre ; la colonne 'hour' (0–23)
    sert d'index. 'weekday_kwh' et 'weekend_kwh' sont les consommations moyennes
    (kWh) de chaque heure, respectivement en semaine et le week-end.

    Args:
        path         : chemin du fichier CSV
        annual_scale : multiplicateur global appliqué au profil
        enabled      : active la consommation

    Returns:
        ConsumptionConfig prêt à être passé à SiteConfig(consumption=...)
    """
    df = pd.read_csv(path)

    expected = {"hour", "weekday_kwh", "weekend_kwh"}
    missing = expected - set(df.columns)
    if missing:
        raise ValueError(
            f"Colonnes manquantes dans {path}: {sorted(missing)}. "
            f"Colonnes attendues: {sorted(expected)}."
        )

    df = df.set_index("hour").sort_index()
    if list(df.index) != list(range(24)):
        raise ValueError(
            f"Le CSV doit contenir exactement les heures 0..23 "
            f"(trouvé: {list(df.index)})."
        )

    return ConsumptionConfig(
        weekday_kwh=df["weekday_kwh"].astype(float).tolist(),
        weekend_kwh=df["weekend_kwh"].astype(float).tolist(),
        annual_scale=annual_scale,
        enabled=enabled,
    )
