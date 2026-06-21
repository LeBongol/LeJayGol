"""
Configuration du système énergétique.
Modifie ces paramètres pour ton site, ou passe-les à SiteConfig().
"""
from dataclasses import dataclass, field


# ─── Localisations prédéfinies au Québec ──────────────────────────────────────
LOCATIONS = {
    "montreal":       {"lat": 45.5017, "lon": -73.5673, "name": "Montréal"},
    "quebec":         {"lat": 46.8139, "lon": -71.2080, "name": "Québec"},
    "gatineau":       {"lat": 45.4765, "lon": -75.7013, "name": "Gatineau"},
    "chicoutimi":     {"lat": 48.4278, "lon": -71.0793, "name": "Chicoutimi"},
    "rouyn":          {"lat": 48.1427, "lon": -77.7793, "name": "Rouyn-Noranda"},
    "sept_iles":      {"lat": 50.2906, "lon": -66.3767, "name": "Sept-Îles"},
    "sherbrooke":     {"lat": 45.4042, "lon": -71.8929, "name": "Sherbrooke"},
    "trois_rivieres": {"lat": 46.3432, "lon": -72.5453, "name": "Trois-Rivières"},
}


@dataclass
class SolarConfig:
    """Paramètres du système solaire photovoltaïque."""
    area_m2: float = 30.0          # Surface totale des panneaux (m²)
    efficiency_pct: float = 20.0   # Efficacité nominale du panneau (%)
    azimuth_deg: float = 180.0     # 0=Nord, 90=Est, 180=Sud (optimal QC), 270=Ouest
    tilt_deg: float = 40.0         # Inclinaison par rapport à l'horizontal (° )
    soiling_loss_pct: float = 5.0    # Pertes DC : salissure, neige, mismatch (%)
    dc_wiring_loss_pct: float = 2.0  # Pertes de câblage DC (%)
    inverter_eff_pct: float = 96.0   # Rendement de l'onduleur DC→AC (%)
    inverter_ac_kw: float = 0.0      # Calibre AC de l'onduleur (kW ; 0 = pas d'écrêtage)
    temp_coeff: float = -0.004       # Coefficient thermique (%/°C, typique -0.4%/°C)
    enabled: bool = True


@dataclass
class WindConfig:
    """Paramètres de l'éolienne (courbe de puissance cubique)."""
    rated_kw: float = 5.0          # Puissance nominale à la vitesse nominale (kW)
    rated_speed_ms: float = 12.0   # Vitesse de vent nominale (m/s)
    cutin_speed_ms: float = 3.0    # Vitesse de démarrage (cut-in, m/s)
    cutout_speed_ms: float = 25.0  # Vitesse d'arrêt (cut-out, m/s)
    hub_height_m: float = 20.0     # Hauteur du mât (m)
    wind_shear_exp: float = 0.14   # Exposant loi de puissance pour correction hauteur
    enabled: bool = True


@dataclass
class BatteryConfig:
    """Paramètres du système de stockage."""
    capacity_kwh: float = 20.0     # Capacité totale (kWh)
    dod_pct: float = 80.0          # Profondeur de décharge maximale (%)
    roundtrip_eff_pct: float = 92.0 # Efficacité aller-retour (%)
    max_power_kw: float = 5.0       # Puissance max de charge/décharge (kW ; 0 = illimité)
    initial_soc_pct: float = 50.0  # État de charge initial (%)
    enabled: bool = True


# ─── Profils de consommation typiques (kWh moyens par heure, index 0h→23h) ────
# Maison québécoise moyenne. Le week-end consomme plus (présence à la maison).
# Personnalisable via SiteConfig.consumption ou import CSV (lecode/consumption.py).
TYPICAL_WEEKDAY_KWH = [
    0.8, 0.7, 0.7, 0.7, 0.8, 1.0,   # 0h–5h  : nuit, charge de base
    1.4, 1.9, 1.7, 1.2, 1.0, 1.0,   # 6h–11h : pointe du matin
    1.1, 1.0, 0.9, 1.0, 1.3, 1.9,   # 12h–17h: creux de journée (occupants absents)
    2.3, 2.2, 1.9, 1.6, 1.2, 0.9,   # 18h–23h: pointe du soir
]
TYPICAL_WEEKEND_KWH = [
    1.0, 0.9, 0.8, 0.8, 0.8, 0.9,   # 0h–5h
    1.0, 1.3, 1.7, 2.0, 2.1, 2.2,   # 6h–11h : lever plus tard, matinée active
    2.2, 2.0, 1.8, 1.8, 2.0, 2.3,   # 12h–17h: présence toute la journée
    2.6, 2.5, 2.2, 1.9, 1.5, 1.2,   # 18h–23h
]


@dataclass
class ConsumptionConfig:
    """
    Profil de consommation de la maison : 24 valeurs horaires moyennes (kWh),
    distinctes pour la semaine (lun–ven) et le week-end (sam–dim).
    """
    weekday_kwh: list = field(default_factory=lambda: list(TYPICAL_WEEKDAY_KWH))
    weekend_kwh: list = field(default_factory=lambda: list(TYPICAL_WEEKEND_KWH))
    annual_scale: float = 1.0   # Multiplicateur global (caler sur une facture réelle)
    enabled: bool = True

    @property
    def annual_kwh_estimate(self) -> float:
        """Estimation annuelle (~261 jours de semaine + ~104 jours de week-end)."""
        total = sum(self.weekday_kwh) * 261 + sum(self.weekend_kwh) * 104
        return total * self.annual_scale


# ─── Prix du marché pour la revente du surplus (CAD/kWh, par heure 0h→23h) ─────
# Profil horaire représentatif d'un marché de gros (creux la nuit, pointe en soirée).
# NOTE : Hydro-Québec rémunère le résidentiel par MESURAGE NET (crédits kWh au tarif
# de détail), pas par vente au prix du marché. Le mode "market" est donc une
# hypothèse paramétrable via TariffConfig.export_mode ; ajuste les prix au besoin.
MARKET_PRICE_24H_CAD = [
    0.025, 0.022, 0.020, 0.020, 0.022, 0.028,   # 0h–5h  : nuit, prix bas
    0.038, 0.050, 0.048, 0.042, 0.038, 0.036,   # 6h–11h : pointe du matin
    0.035, 0.034, 0.034, 0.036, 0.044, 0.058,   # 12h–17h
    0.072, 0.070, 0.058, 0.046, 0.036, 0.030,   # 18h–23h: pointe du soir
]


@dataclass
class TariffConfig:
    """
    Tarification de l'électricité.
      - Achat (réseau → maison) : Tarif D d'Hydro-Québec (redevance + 2 paliers/jour).
      - Vente (maison → réseau) : surplus au prix du marché horaire, OU mesurage net.
    Valeurs d'achat ≈ Tarif D 2024 — à vérifier sur le tarif courant d'Hydro-Québec.
    """
    # Achat
    daily_charge_cad: float = 0.4176        # Redevance d'abonnement (CAD/jour)
    tier1_kwh_per_day: float = 40.0         # 1er palier : N premiers kWh/jour
    tier1_price_cad: float = 0.0670         # Prix 1er palier (CAD/kWh)
    tier2_price_cad: float = 0.1035         # Prix 2e palier (CAD/kWh)
    # Vente du surplus
    export_mode: str = "market"             # "market" (prix horaire) ou "net_metering"
    export_price_24h: list = field(default_factory=lambda: list(MARKET_PRICE_24H_CAD))


@dataclass
class CostConfig:
    """Coûts d'installation (CAD)."""
    solar_cad_per_kw: float = 2800.0        # Panneaux + onduleur, par kW crête
    battery_cad_per_kwh: float = 900.0      # Stockage installé, par kWh
    wind_cad_per_kw: float = 4000.0         # Éolienne, par kW nominal
    fixed_cad: float = 0.0                  # Coûts fixes additionnels (permis, raccordement…)


@dataclass
class EconomicsConfig:
    """Hypothèses d'analyse financière sur la durée de vie du projet."""
    project_years: int = 25                 # Horizon d'analyse (ans)
    discount_rate: float = 0.04             # Taux d'actualisation (pour la VAN)
    price_escalation: float = 0.03          # Hausse annuelle du prix de l'électricité
    solar_degradation: float = 0.005        # Perte de rendement des panneaux (/an)
    battery_life_years: int = 12            # Remplacement batterie (0 = jamais)


@dataclass
class SiteConfig:
    """Configuration complète d'un site."""
    location_key: str = "montreal"   # Clé dans LOCATIONS, ou utiliser lat/lon directement
    lat: float = None                # Latitude (override location_key si défini)
    lon: float = None                # Longitude (override location_key si défini)
    site_name: str = ""              # Nom personnalisé du site
    year: int = 2023                 # Année de référence pour les données météo

    solar: SolarConfig = field(default_factory=SolarConfig)
    wind: WindConfig = field(default_factory=WindConfig)
    battery: BatteryConfig = field(default_factory=BatteryConfig)
    consumption: ConsumptionConfig = field(default_factory=ConsumptionConfig)
    tariff: TariffConfig = field(default_factory=TariffConfig)
    costs: CostConfig = field(default_factory=CostConfig)
    economics: EconomicsConfig = field(default_factory=EconomicsConfig)

    def get_coords(self) -> tuple[float, float]:
        if self.lat is not None and self.lon is not None:
            return self.lat, self.lon
        loc = LOCATIONS.get(self.location_key)
        if not loc:
            raise ValueError(f"Location inconnue: '{self.location_key}'. Choix: {list(LOCATIONS)}")
        return loc["lat"], loc["lon"]

    def get_name(self) -> str:
        if self.site_name:
            return self.site_name
        loc = LOCATIONS.get(self.location_key)
        return loc["name"] if loc else f"{self.lat},{self.lon}"
