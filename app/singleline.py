"""
Schéma unifilaire dynamique de l'installation (Plotly).

Des boîtes « cartes » reliées par des flèches, avec l'énergie annuelle (kWh) qui
transite à chaque nœud et les pertes (en rouge) à chaque étage. Alimenté par
lecode.energy_flows(result), donc se met à jour avec les réglages.
"""
import plotly.graph_objects as go

# Couleurs fixes (cartes lisibles quel que soit le thème clair/sombre de la page)
C_FILL = "#EDEFF2"
C_TXT = "#1F2933"
C_BORDER = "#9AA5B1"
C_ARROW = "#7B8794"
C_LOSS = "#D85A30"


def _box(fig, x0, y0, x1, y1, title, value="", sub=""):
    fig.add_shape(type="rect", x0=x0, y0=y0, x1=x1, y1=y1, xref="x", yref="y",
                  line=dict(color=C_BORDER, width=1), fillcolor=C_FILL, layer="below")
    txt = f"<b>{title}</b>"
    if value:
        txt += f"<br>{value}"
    if sub:
        txt += f"<br><span style='font-size:10px'>{sub}</span>"
    fig.add_annotation(x=(x0 + x1) / 2, y=(y0 + y1) / 2, text=txt, showarrow=False,
                       align="center", font=dict(size=12, color=C_TXT))


def _arrow(fig, x0, y0, x1, y1, both=False):
    fig.add_annotation(x=x1, y=y1, ax=x0, ay=y0, xref="x", yref="y", axref="x", ayref="y",
                       text="", showarrow=True, arrowhead=2, arrowsize=1.1,
                       arrowwidth=1.3, arrowcolor=C_ARROW)
    if both:
        fig.add_annotation(x=x0, y=y0, ax=x1, ay=y1, xref="x", yref="y", axref="x", ayref="y",
                           text="", showarrow=True, arrowhead=2, arrowsize=1.1,
                           arrowwidth=1.3, arrowcolor=C_ARROW)


def _loss(fig, x, y, kwh):
    if kwh and kwh > 0.5:
        fig.add_annotation(x=x, y=y, text=f"−{kwh:,.0f} kWh", showarrow=False,
                           font=dict(size=10, color=C_LOSS))


def single_line_figure(result, flows):
    cfg = result.config
    fig = go.Figure()

    # ── Boîtes ────────────────────────────────────────────────────────────────
    _box(fig, 2, 54, 22, 70, "Panneaux PV", f"{flows['solar_dc_gross_kwh']:,.0f} kWh",
         f"{cfg.solar.area_m2:.0f} m² · {cfg.solar.efficiency_pct:.0f}%")
    _box(fig, 28, 54, 48, 70, "Convertisseur", f"{flows['solar_ac_kwh']:,.0f} kWh AC",
         f"η {cfg.solar.inverter_eff_pct:.0f}%")
    _box(fig, 54, 54, 76, 70, "Cadre électrique", f"{flows['production_kwh']:,.0f} kWh",
         "tableau AC")
    _box(fig, 82, 54, 98, 70, "Maison", f"{flows['consumption_kwh']:,.0f} kWh", "charges")
    _box(fig, 28, 16, 48, 32, "Éolienne", f"{flows['wind_ac_kwh']:,.0f} kWh",
         "activée" if cfg.wind.enabled else "désactivée")
    _box(fig, 51, 16, 69, 32, "Batterie",
         f"↑{flows['battery_charged_kwh']:,.0f}  ↓{flows['battery_discharged_kwh']:,.0f}",
         f"{cfg.battery.capacity_kwh:.0f} kWh")
    _box(fig, 73, 16, 91, 32, "Réseau",
         f"↓{flows['import_kwh']:,.0f}  ↑{flows['export_kwh']:,.0f}", "import / export")

    # ── Flèches ───────────────────────────────────────────────────────────────
    _arrow(fig, 22, 62, 27, 62)             # PV → convertisseur
    _arrow(fig, 48, 62, 53, 62)             # convertisseur → cadre
    _arrow(fig, 76, 62, 81, 62)             # cadre → maison
    _arrow(fig, 38, 32, 38, 53)             # éolienne → convertisseur
    _arrow(fig, 60, 53, 60, 33, both=True)  # cadre ↔ batterie
    _arrow(fig, 74, 53, 74, 33, both=True)  # cadre ↔ réseau

    # ── Pertes (rouge) ────────────────────────────────────────────────────────
    _loss(fig, 25, 66, flows["solar_dc_loss_kwh"])
    _loss(fig, 51, 66, flows["solar_inverter_loss_kwh"] + flows["solar_clip_loss_kwh"])
    _loss(fig, 65, 43, flows["battery_loss_kwh"])

    fig.update_layout(
        xaxis=dict(visible=False, range=[0, 100], fixedrange=True),
        yaxis=dict(visible=False, range=[10, 76], fixedrange=True),
        height=300, margin=dict(l=6, r=6, t=6, b=6),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig
