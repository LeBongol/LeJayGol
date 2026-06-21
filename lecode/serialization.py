"""
Sérialisation d'un SiteConfig vers/depuis un dict ou un fichier JSON.
Sert à sauvegarder et partager des scénarios (dossier scenarios/, versionné git).
"""
import json
import dataclasses

from .config import (
    SiteConfig, SolarConfig, WindConfig, BatteryConfig,
    ConsumptionConfig, TariffConfig, CostConfig, EconomicsConfig,
)

# Sous-configurations imbriquées de SiteConfig
_SUBCONFIGS = {
    "solar": SolarConfig,
    "wind": WindConfig,
    "battery": BatteryConfig,
    "consumption": ConsumptionConfig,
    "tariff": TariffConfig,
    "costs": CostConfig,
    "economics": EconomicsConfig,
}


def to_dict(config: SiteConfig) -> dict:
    """SiteConfig → dict (entièrement sérialisable en JSON)."""
    return dataclasses.asdict(config)


def from_dict(data: dict) -> SiteConfig:
    """dict → SiteConfig (reconstruit les sous-configurations)."""
    kwargs = {}
    for key, value in data.items():
        if key in _SUBCONFIGS and isinstance(value, dict):
            kwargs[key] = _SUBCONFIGS[key](**value)
        else:
            kwargs[key] = value
    return SiteConfig(**kwargs)


def save_json(config: SiteConfig, path: str) -> None:
    """Sauvegarde un scénario dans un fichier JSON lisible."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(to_dict(config), f, ensure_ascii=False, indent=2)


def load_json(path: str) -> SiteConfig:
    """Charge un scénario depuis un fichier JSON."""
    with open(path, encoding="utf-8") as f:
        return from_dict(json.load(f))
