"""
Module de visualisation des résultats de production.
Génère des graphiques matplotlib sauvegardés en PNG ou affichés à l'écran.
"""
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib.gridspec import GridSpec

# Palette cohérente
COLORS = {
    "solar":   "#EF9F27",
    "wind":    "#378ADD",
    "total":   "#1D9E75",
    "battery": "#534AB7",
    "export":  "#D85A30",
    "bg":      "#F8F8F6",
    "grid":    "#E5E5E0",
}

MONTHS_FR = ["Jan","Fév","Mar","Avr","Mai","Jun","Jul","Aoû","Sep","Oct","Nov","Déc"]


def plot_annual_overview(result, save_path: str = None, show: bool = True):
    """
    4 graphiques sur une figure :
    1. Production mensuelle (barres empilées solaire + éolienne)
    2. Profil horaire moyen par saison
    3. Heatmap production totale (heure × mois)
    4. Histogramme de distribution de la puissance
    """
    hourly = result.hourly
    cfg = result.config

    fig = plt.figure(figsize=(16, 12), facecolor=COLORS["bg"])
    fig.suptitle(
        f"Production énergétique — {cfg.get_name()} ({cfg.year})\n"
        f"Solaire {cfg.solar.area_m2} m² | "
        f"Éolienne {cfg.wind.rated_kw} kW | "
        f"Batterie {cfg.battery.capacity_kwh} kWh",
        fontsize=13, fontweight="bold", y=0.98
    )
    gs = GridSpec(2, 3, figure=fig, hspace=0.4, wspace=0.35)

    # ── 1. Production mensuelle ──────────────────────────────────────────────
    ax1 = fig.add_subplot(gs[0, :2])
    monthly = result.monthly_summary()
    x = np.arange(12)
    ax1.bar(x, monthly["solar_kwh"], label="Solaire", color=COLORS["solar"], width=0.6)
    ax1.bar(x, monthly["wind_kwh"],  label="Éolienne", color=COLORS["wind"],
            bottom=monthly["solar_kwh"], width=0.6)
    ax1.set_xticks(x)
    ax1.set_xticklabels(MONTHS_FR, fontsize=9)
    ax1.set_ylabel("kWh")
    ax1.set_title("Production mensuelle", fontsize=11)
    ax1.legend(fontsize=9)
    ax1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    _style_ax(ax1)

    # ── 2. Profil horaire moyen par saison ───────────────────────────────────
    ax2 = fig.add_subplot(gs[0, 2])
    seasons = {
        "Hiver (Jan)":    [1],
        "Printemps (Avr)": [4],
        "Été (Jul)":      [7],
        "Automne (Oct)":  [10],
    }
    season_colors = ["#185FA5", "#639922", "#D85A30", "#BA7517"]
    h_labels = list(range(24))
    for (s_name, months), s_col in zip(seasons.items(), season_colors):
        mask = hourly["month"].isin(months)
        avg = hourly[mask].groupby("hour")["total_w"].mean() / 1000
        ax2.plot(h_labels, avg.reindex(h_labels, fill_value=0),
                 label=s_name, color=s_col, linewidth=1.8)
    ax2.set_xlabel("Heure")
    ax2.set_ylabel("kW moyen")
    ax2.set_title("Profil horaire par saison", fontsize=11)
    ax2.legend(fontsize=8)
    ax2.set_xticks([0, 6, 12, 18, 23])
    _style_ax(ax2)

    # ── 3. Heatmap heure × mois ──────────────────────────────────────────────
    ax3 = fig.add_subplot(gs[1, :2])
    pivot = hourly.groupby(["month", "hour"])["total_w"].mean().unstack(level=0) / 1000
    pivot = pivot.reindex(index=range(24), columns=range(1, 13), fill_value=0)
    im = ax3.imshow(
        pivot.values, aspect="auto", cmap="YlOrRd",
        extent=[0.5, 12.5, 23.5, -0.5]
    )
    ax3.set_xticks(range(1, 13))
    ax3.set_xticklabels(MONTHS_FR, fontsize=8)
    ax3.set_yticks([0, 6, 12, 18, 23])
    ax3.set_yticklabels(["0h","6h","12h","18h","23h"], fontsize=8)
    ax3.set_title("Heatmap puissance moy. (kW) — heure × mois", fontsize=11)
    plt.colorbar(im, ax=ax3, label="kW", shrink=0.8)

    # ── 4. Distribution puissance + SoC ──────────────────────────────────────
    ax4 = fig.add_subplot(gs[1, 2])
    nonzero = hourly["total_w"][hourly["total_w"] > 10] / 1000
    ax4.hist(nonzero, bins=40, color=COLORS["total"], alpha=0.75, edgecolor="white", linewidth=0.3)
    ax4.set_xlabel("Puissance produite (kW)")
    ax4.set_ylabel("Heures/an")
    ax4.set_title("Distribution de la production\n(heures > 10 W)", fontsize=11)
    ax4.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.1f}"))
    _style_ax(ax4)

    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches="tight", facecolor=COLORS["bg"])
        print(f"  ✓ Graphique sauvegardé : {save_path}")
    if show:
        plt.show()
    plt.close(fig)


def plot_parametric_results(
    df: pd.DataFrame,
    x_param: str,
    hue_param: str = None,
    save_path: str = None,
    show: bool = True,
):
    """
    Graphique des résultats d'une étude paramétrique.
    Barres groupées : production totale par valeur de x_param, colorées par hue_param.
    """
    fig, ax = plt.subplots(figsize=(12, 5), facecolor=COLORS["bg"])

    if hue_param and hue_param in df.columns:
        groups = df[hue_param].unique()
        n = len(groups)
        x = np.arange(df[x_param].nunique())
        width = 0.8 / n
        x_vals = df[x_param].unique()
        cmap = plt.colormaps["tab10"].resampled(n)

        for i, grp in enumerate(groups):
            sub = df[df[hue_param] == grp]
            sub = sub.set_index(x_param).reindex(x_vals)
            offset = (i - n / 2 + 0.5) * width
            ax.bar(x + offset, sub["annual_total_kwh"].fillna(0),
                   width=width * 0.9, label=f"{hue_param}={grp}",
                   color=cmap(i), alpha=0.85)
        ax.set_xticks(x)
        ax.set_xticklabels([str(v) for v in x_vals], rotation=30, ha="right")
    else:
        grouped = df.groupby(x_param)["annual_total_kwh"].mean()
        ax.bar(range(len(grouped)), grouped.values, color=COLORS["total"], alpha=0.8)
        ax.set_xticks(range(len(grouped)))
        ax.set_xticklabels([str(v) for v in grouped.index], rotation=30, ha="right")

    ax.set_xlabel(x_param)
    ax.set_ylabel("Production totale (kWh/an)")
    ax.set_title(f"Étude paramétrique — Impact de {x_param}", fontsize=12)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    if hue_param:
        ax.legend(fontsize=9)
    _style_ax(ax)
    fig.tight_layout()

    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches="tight", facecolor=COLORS["bg"])
        print(f"  ✓ Graphique sauvegardé : {save_path}")
    if show:
        plt.show()
    plt.close(fig)


def plot_balance(result, save_path: str = None, show: bool = True):
    """
    Bilan production vs consommation (2 panneaux) :
      1. Journée moyenne — production vs consommation semaine / week-end + SoC batterie
      2. Bilan mensuel — production vs consommation + autosuffisance mensuelle
    """
    hourly = result.hourly
    cfg = result.config
    idx = hourly.index
    hours = list(range(24))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 5.5), facecolor=COLORS["bg"])
    fig.suptitle(
        f"Bilan énergétique — {cfg.get_name()} ({cfg.year})    "
        f"Autosuffisance {result.self_sufficiency_pct:.0f} %  ·  "
        f"Autoconsommation {result.self_consumption_pct:.0f} %",
        fontsize=12, fontweight="bold", y=1.0,
    )

    # ── 1. Journée moyenne : production vs consommation ───────────────────────
    prod_avg = (hourly.groupby("hour")["total_w"].mean() / 1000).reindex(hours, fill_value=0)
    is_we = np.asarray(idx.dayofweek) >= 5
    cons_wd = hourly[~is_we].groupby("hour")["consumption_kwh"].mean().reindex(hours, fill_value=0)
    cons_we = hourly[is_we].groupby("hour")["consumption_kwh"].mean().reindex(hours, fill_value=0)

    ax1.fill_between(hours, prod_avg, color=COLORS["solar"], alpha=0.30)
    ax1.plot(hours, prod_avg, color=COLORS["solar"], linewidth=1.8, label="Production")
    ax1.plot(hours, cons_wd, color=COLORS["export"], linewidth=1.8, label="Conso. semaine")
    ax1.plot(hours, cons_we, color=COLORS["battery"], linewidth=1.8, linestyle="--",
             label="Conso. week-end")
    ax1.set_xlabel("Heure")
    ax1.set_ylabel("kW moyen")
    ax1.set_title("Journée moyenne : production vs consommation", fontsize=11)
    ax1.set_xticks([0, 6, 12, 18, 23])
    ax1.legend(fontsize=8, loc="upper left")
    _style_ax(ax1)

    if cfg.battery.enabled:
        soc_avg = hourly.groupby("hour")["soc_pct"].mean().reindex(hours, fill_value=0)
        ax1b = ax1.twinx()
        ax1b.plot(hours, soc_avg, color=COLORS["total"], linewidth=1.2, alpha=0.6)
        ax1b.set_ylabel("SoC batterie (%)", color=COLORS["total"])
        ax1b.set_ylim(0, 100)
        ax1b.tick_params(axis="y", labelcolor=COLORS["total"])
        ax1b.spines[["top"]].set_visible(False)

    # ── 2. Bilan mensuel : production vs consommation ─────────────────────────
    m = result.monthly_summary().reindex(range(1, 13), fill_value=0)
    prod_m = (m["solar_kwh"] + m["wind_kwh"]).values
    cons_m = m["consumption_kwh"].values
    imp_m = m["import_kwh"].values
    x = np.arange(12)
    ax2.bar(x - 0.2, prod_m, width=0.4, color=COLORS["total"], label="Production")
    ax2.bar(x + 0.2, cons_m, width=0.4, color=COLORS["export"], alpha=0.85, label="Consommation")
    ax2.set_xticks(x)
    ax2.set_xticklabels(MONTHS_FR, fontsize=9)
    ax2.set_ylabel("kWh")
    ax2.set_title("Bilan mensuel : production vs consommation", fontsize=11)
    ax2.legend(fontsize=8, loc="upper center")
    ax2.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    _style_ax(ax2)

    with np.errstate(divide="ignore", invalid="ignore"):
        ss_m = np.where(cons_m > 0, (1 - imp_m / cons_m) * 100, 0)
    ax2b = ax2.twinx()
    ax2b.plot(x, ss_m, color=COLORS["battery"], linewidth=1.8, marker="o", markersize=3)
    ax2b.set_ylabel("Autosuffisance (%)", color=COLORS["battery"])
    ax2b.set_ylim(0, 105)
    ax2b.tick_params(axis="y", labelcolor=COLORS["battery"])
    ax2b.spines[["top"]].set_visible(False)

    fig.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches="tight", facecolor=COLORS["bg"])
        print(f"  ✓ Graphique sauvegardé : {save_path}")
    if show:
        plt.show()
    plt.close(fig)


def plot_economics(result, econ, save_path: str = None, show: bool = True):
    """
    Analyse économique (2 panneaux) :
      1. Facture annuelle sans vs avec système (+ économie)
      2. Flux de trésorerie cumulé sur l'horizon + point de rentabilité (payback)
    """
    cfg = result.config
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5), facecolor=COLORS["bg"])
    fig.suptitle(f"Analyse économique — {cfg.get_name()} ({cfg.year})",
                 fontsize=12, fontweight="bold", y=1.0)

    # ── 1. Facture annuelle : sans vs avec système ────────────────────────────
    labels = ["Sans système", "Avec système"]
    vals = [econ.bill_without_cad, econ.bill_with_cad]
    ax1.bar(labels, vals, color=[COLORS["export"], COLORS["total"]], width=0.55)
    for i, v in enumerate(vals):
        ax1.text(i, v, f"{v:,.0f} $", ha="center", va="bottom", fontsize=10)
    ax1.set_ylabel("Facture ($/an)")
    ax1.set_title(f"Facture annuelle — économie {econ.annual_savings_cad:,.0f} $/an",
                  fontsize=11)
    ax1.set_ylim(0, max(vals) * 1.18 if max(vals) > 0 else 1)
    ax1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    _style_ax(ax1)

    # ── 2. Retour sur investissement ──────────────────────────────────────────
    years = np.arange(1, econ.project_years + 1)
    cum = np.asarray(econ.cumulative_cashflow_cad)
    ax2.axhline(0, color=COLORS["grid"], linewidth=1)
    ax2.plot(years, cum, color=COLORS["battery"], linewidth=2)
    ax2.fill_between(years, cum, 0, where=cum >= 0, color=COLORS["total"], alpha=0.15)
    ax2.fill_between(years, cum, 0, where=cum < 0, color=COLORS["export"], alpha=0.10)
    if np.isfinite(econ.simple_payback_years) and econ.simple_payback_years <= econ.project_years:
        ax2.axvline(econ.simple_payback_years, color=COLORS["solar"], linewidth=1.5,
                    linestyle="--")
        ax2.annotate(f"~{econ.simple_payback_years:.0f} ans",
                     xy=(econ.simple_payback_years, 0), xytext=(6, 8),
                     textcoords="offset points", fontsize=9, color=COLORS["solar"])
    ax2.set_xlabel("Année")
    ax2.set_ylabel("Flux cumulé ($)")
    ax2.set_title(f"Retour sur investissement — VAN {econ.npv_cad:,.0f} $", fontsize=11)
    ax2.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    _style_ax(ax2)

    fig.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches="tight", facecolor=COLORS["bg"])
        print(f"  ✓ Graphique sauvegardé : {save_path}")
    if show:
        plt.show()
    plt.close(fig)


def _style_ax(ax):
    ax.set_facecolor(COLORS["bg"])
    ax.grid(color=COLORS["grid"], linewidth=0.6, linestyle="--", alpha=0.7)
    ax.spines[["top","right"]].set_visible(False)