"""
Point d'entrée — analyse énergétique ET économique d'une maison à Gatineau.

Lancer depuis la racine du projet :
    python main.py

Le script télécharge la météo (Open-Meteo), calcule la production solaire +
éolienne, applique le profil de consommation, simule la batterie (charge/décharge),
puis valorise la facture, la revente du surplus au prix du marché, et le retour
sur investissement. Affiche un résumé et sauvegarde trois graphiques.
"""
import matplotlib
matplotlib.use("Agg")  # backend non-interactif : sauvegarde PNG sans ouvrir de fenêtre

import os
from lecode import SiteConfig, run_site, compute_economics
from lecode.visualization import plot_annual_overview, plot_balance, plot_economics

# Profil de consommation personnalisé (CSV) :
#     from lecode import load_consumption_csv
#     config.consumption = load_consumption_csv("data/consumption_sample.csv")


def main():
    # ─── Configuration du site ────────────────────────────────────────────────
    config = SiteConfig(
        location_key="gatineau",
        year=2023,
    )
    # Exemples d'ajustements :
    #     config.solar.area_m2 = 40
    #     config.tariff.export_mode = "net_metering"   # au lieu du prix du marché
    #     config.consumption.annual_scale = 18000 / config.consumption.annual_kwh_estimate

    print(f"\n  Analyse énergétique — {config.get_name()} ({config.year})")
    print(f"  Consommation maison visée : ~{config.consumption.annual_kwh_estimate:,.0f} kWh/an")
    print("  Téléchargement météo + calcul...\n")

    # ─── Simulation physique ──────────────────────────────────────────────────
    result = run_site(config)
    print(result.summary())

    # ─── Analyse économique ───────────────────────────────────────────────────
    econ = compute_economics(result)
    print(econ.summary())

    # ─── Graphiques ───────────────────────────────────────────────────────────
    os.makedirs("output", exist_ok=True)
    base = os.path.join("output", f"{config.location_key}_{config.year}")
    plot_annual_overview(result, save_path=f"{base}_production.png", show=False)
    plot_balance(result, save_path=f"{base}_bilan.png", show=False)
    plot_economics(result, econ, save_path=f"{base}_economie.png", show=False)
    print(f"\n  Graphiques sauvegardés dans output/ :\n"
          f"    {config.location_key}_{config.year}_production.png\n"
          f"    {config.location_key}_{config.year}_bilan.png\n"
          f"    {config.location_key}_{config.year}_economie.png\n")


if __name__ == "__main__":
    main()
