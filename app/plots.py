"""
Graphiques Plotly interactifs de la page Configuration.
Chaque fonction prend un SiteResult (et éventuellement un EconomicsResult) et
renvoie une figure Plotly.
"""
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

MONTHS = ["Jan", "Fév", "Mar", "Avr", "Mai", "Jun",
          "Jul", "Aoû", "Sep", "Oct", "Nov", "Déc"]
C_SOLAR = "#EF9F27"
C_TOTAL = "#1D9E75"
C_CONS = "#D85A30"
C_BAT = "#534AB7"


def _legend(fig, height=380):
    fig.update_layout(
        margin=dict(t=30, b=10, l=10, r=10), height=height,
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1.0),
    )
    return fig


def monthly_balance_fig(result):
    """Production vs consommation, mois par mois."""
    m = result.monthly_summary().reindex(range(1, 13), fill_value=0)
    prod = (m["solar_kwh"] + m["wind_kwh"]).values
    cons = m["consumption_kwh"].values
    fig = go.Figure()
    fig.add_bar(x=MONTHS, y=prod, name="Production", marker_color=C_TOTAL)
    fig.add_bar(x=MONTHS, y=cons, name="Consommation", marker_color=C_CONS)
    fig.update_layout(barmode="group", yaxis_title="kWh")
    return _legend(fig)


def average_day_fig(result):
    """Journée moyenne : production vs consommation semaine/week-end + SoC batterie."""
    h = result.hourly
    hours = list(range(24))
    prod = (h.groupby("hour")["total_w"].mean() / 1000).reindex(hours, fill_value=0).values
    is_we = np.asarray(h.index.dayofweek) >= 5
    cwd = h[~is_we].groupby("hour")["consumption_kwh"].mean().reindex(hours, fill_value=0).values
    cwe = h[is_we].groupby("hour")["consumption_kwh"].mean().reindex(hours, fill_value=0).values

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_scatter(x=hours, y=prod, name="Production", mode="lines",
                    line=dict(color=C_SOLAR), fill="tozeroy")
    fig.add_scatter(x=hours, y=cwd, name="Conso. semaine", mode="lines", line=dict(color=C_CONS))
    fig.add_scatter(x=hours, y=cwe, name="Conso. week-end", mode="lines",
                    line=dict(color=C_BAT, dash="dash"))
    if result.config.battery.enabled:
        soc = h.groupby("hour")["soc_pct"].mean().reindex(hours, fill_value=0).values
        fig.add_scatter(x=hours, y=soc, name="SoC batterie", mode="lines",
                        line=dict(color=C_TOTAL, width=1.5), opacity=0.6, secondary_y=True)
        fig.update_yaxes(title_text="SoC (%)", range=[0, 100], secondary_y=True)
    fig.update_xaxes(title_text="Heure")
    fig.update_yaxes(title_text="kW moyen", secondary_y=False)
    return _legend(fig)


def economics_fig(result, econ):
    """Facture sans/avec système + flux de trésorerie cumulé (payback)."""
    fig = make_subplots(rows=1, cols=2, column_widths=[0.35, 0.65],
                        subplot_titles=("Facture annuelle", "Retour sur investissement"))
    fig.add_bar(x=["Sans", "Avec"], y=[econ.bill_without_cad, econ.bill_with_cad],
                marker_color=[C_CONS, C_TOTAL], showlegend=False, row=1, col=1)
    years = list(range(1, econ.project_years + 1))
    fig.add_scatter(x=years, y=econ.cumulative_cashflow_cad, mode="lines",
                    line=dict(color=C_BAT, width=2), showlegend=False, row=1, col=2)
    fig.add_hline(y=0, line=dict(color="#999999", dash="dash"), row=1, col=2)
    fig.update_yaxes(title_text="$/an", row=1, col=1)
    fig.update_yaxes(title_text="Flux cumulé ($)", row=1, col=2)
    fig.update_xaxes(title_text="Année", row=1, col=2)
    fig.update_layout(margin=dict(t=40, b=10, l=10, r=10), height=380)
    return fig
