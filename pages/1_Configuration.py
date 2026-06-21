"""
Page 1 — Configuration & Test (un scénario fixe).

Lit les réglages depuis la sidebar, lance la simulation, et affiche : les
indicateurs clés, le schéma unifilaire dynamique (avec les pertes par étage),
et les graphiques détaillés (bilan mensuel, journée moyenne, économie).
"""
import math

import streamlit as st

from app.widgets import sidebar_config
from app.cache import run_cached
from app.singleline import single_line_figure
from app.plots import monthly_balance_fig, average_day_fig, economics_fig
from lecode import energy_flows

st.set_page_config(page_title="Configuration & Test", page_icon="⚙️", layout="wide")
st.title("⚙️ Configuration & Test")

# ── Réglages → config → simulation ────────────────────────────────────────────
config = sidebar_config()

with st.spinner("Téléchargement météo + calcul…"):
    result, econ = run_cached(config)
flows = energy_flows(result)

st.subheader(f"{config.get_name()} — {config.year}")

# ── Indicateurs clés ──────────────────────────────────────────────────────────
payback = (f"{econ.simple_payback_years:.0f} ans"
           if math.isfinite(econ.simple_payback_years) else "— (non rentable)")

r1 = st.columns(4)
r1[0].metric("Autosuffisance", f"{result.self_sufficiency_pct:.0f} %",
             help="Part de la consommation couverte par le système")
r1[1].metric("Autoconsommation", f"{result.self_consumption_pct:.0f} %",
             help="Part de la production utilisée sur place")
r1[2].metric("Économies", f"{econ.annual_savings_cad:,.0f} $/an")
r1[3].metric("Retour (payback)", payback)

r2 = st.columns(4)
r2[0].metric("Production", f"{result.annual_total_kwh:,.0f} kWh/an")
r2[1].metric("Consommation", f"{result.annual_consumption_kwh:,.0f} kWh/an")
r2[2].metric("Import réseau", f"{result.annual_import_kwh:,.0f} kWh/an")
r2[3].metric("Coût d'installation", f"{econ.capital_cad:,.0f} $")

# ── Schéma unifilaire dynamique ───────────────────────────────────────────────
st.markdown("#### Schéma de l'installation — énergie & pertes")
st.plotly_chart(single_line_figure(result, flows), width="stretch",
                config={"displayModeBar": False})

# ── Graphiques détaillés ──────────────────────────────────────────────────────
t1, t2, t3 = st.tabs(["📅 Bilan mensuel", "🕐 Journée moyenne", "💲 Économie"])
with t1:
    st.plotly_chart(monthly_balance_fig(result), width="stretch")
with t2:
    st.plotly_chart(average_day_fig(result), width="stretch")
with t3:
    st.plotly_chart(economics_fig(result, econ), width="stretch")

# ── Résumé texte (repli) ──────────────────────────────────────────────────────
with st.expander("Voir le résumé détaillé (texte)"):
    st.code(result.summary() + "\n" + econ.summary(), language="text")
