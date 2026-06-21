"""
Étude paramétrique : balaye un (1D) ou deux (2D) paramètres par-dessus une
configuration de base, et produit les graphiques associés.

Le calcul réutilise la météo en cache (get_weather) et mémorise les résultats
par (config de base, grille) via st.cache_data.
"""
import copy
import json
import math
import itertools

import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from lecode import run_site, compute_economics, from_dict, to_dict
from app.cache import get_weather

# Paramètres que l'on peut faire varier : libellé → (clé moteur, bornes, plage par défaut, pas)
PARAM_OPTIONS = {
    "Surface panneaux (m²)":   dict(key="solar.area_m2",        lo=0.0,  hi=100.0, dlo=10.0, dhi=50.0, step=1.0),
    "Efficacité module (%)":   dict(key="solar.efficiency_pct", lo=10.0, hi=24.0,  dlo=16.0, dhi=22.0, step=0.5),
    "Inclinaison (°)":         dict(key="solar.tilt_deg",       lo=0.0,  hi=90.0,  dlo=20.0, dhi=60.0, step=1.0),
    "Puissance éolienne (kW)": dict(key="wind.rated_kw",        lo=0.0,  hi=20.0,  dlo=0.0,  dhi=10.0, step=0.5),
    "Hauteur du mât (m)":      dict(key="wind.hub_height_m",    lo=6.0,  hi=40.0,  dlo=10.0, dhi=30.0, step=1.0),
    "Capacité batterie (kWh)": dict(key="battery.capacity_kwh", lo=0.0,  hi=60.0,  dlo=0.0,  dhi=40.0, step=1.0),
    "Puissance batterie (kW)": dict(key="battery.max_power_kw", lo=0.0,  hi=20.0,  dlo=2.0,  dhi=10.0, step=0.5),
}

# Indicateurs disponibles : libellé → colonne
KPI_OPTIONS = {
    "Autosuffisance (%)":      "self_sufficiency_pct",
    "Autoconsommation (%)":    "self_consumption_pct",
    "Économies ($/an)":        "annual_savings_cad",
    "Payback (ans)":           "payback_years",
    "VAN ($)":                 "npv_cad",
    "Coût d'installation ($)": "capital_cad",
    "Production (kWh/an)":      "annual_total_kwh",
    "Import réseau (kWh/an)":   "annual_import_kwh",
    "Export réseau (kWh/an)":   "annual_export_kwh",
}


def values_for(lo: float, hi: float, points: int) -> list:
    """Valeurs uniques régulièrement espacées dans [lo, hi]."""
    return sorted({round(float(v), 1) for v in np.linspace(lo, hi, points)})


def _set(cfg, key, val):
    sub, attr = key.split(".", 1)
    setattr(getattr(cfg, sub), attr, val)


def _ensure_enabled(cfg, key):
    comp = key.split(".", 1)[0]
    if comp in ("solar", "wind", "battery"):
        setattr(getattr(cfg, comp), "enabled", True)


def _kpis(res, econ) -> dict:
    pb = econ.simple_payback_years
    return {
        "self_sufficiency_pct": res.self_sufficiency_pct,
        "self_consumption_pct": res.self_consumption_pct,
        "annual_savings_cad":   econ.annual_savings_cad,
        "payback_years":        pb if math.isfinite(pb) else None,
        "npv_cad":              econ.npv_cad,
        "capital_cad":          econ.capital_cad,
        "annual_total_kwh":     res.annual_total_kwh,
        "annual_import_kwh":    res.annual_import_kwh,
        "annual_export_kwh":    res.annual_export_kwh,
    }


@st.cache_data(show_spinner="Calcul du balayage…")
def _run_grid(config_json: str, grid_items: tuple) -> pd.DataFrame:
    base = from_dict(json.loads(config_json))
    keys = [k for k, _ in grid_items]
    for k in keys:
        _ensure_enabled(base, k)

    lat, lon = base.get_coords()
    weather_df = get_weather(round(lat, 4), round(lon, 4), int(base.year))
    value_lists = [list(v) for _, v in grid_items]

    rows = []
    for combo in itertools.product(*value_lists):
        cfg = copy.deepcopy(base)
        for k, v in zip(keys, combo):
            _set(cfg, k, v)
        res = run_site(cfg, weather_df=weather_df)
        econ = compute_economics(res)
        row = {keys[i]: combo[i] for i in range(len(keys))}
        row.update(_kpis(res, econ))
        rows.append(row)
    return pd.DataFrame(rows)


def run_grid(base_config, grid: dict) -> pd.DataFrame:
    """Lance un balayage (1D ou 2D) sur la config de base. Résultat mémorisé."""
    config_json = json.dumps(to_dict(base_config), sort_keys=True)
    items = tuple((k, tuple(v)) for k, v in grid.items())
    return _run_grid(config_json, items)


# ─── Figures ──────────────────────────────────────────────────────────────────

def line_1d_fig(df, key, xlabel, prim_col, prim_label, sec_col=None, sec_label=None):
    fig = make_subplots(specs=[[{"secondary_y": sec_col is not None}]])
    x = df[key]
    fig.add_scatter(x=x, y=df[prim_col], name=prim_label, mode="lines+markers",
                    line=dict(color="#1D9E75", width=2))
    fig.update_yaxes(title_text=prim_label, secondary_y=False)
    if sec_col:
        fig.add_scatter(x=x, y=df[sec_col], name=sec_label, mode="lines+markers",
                        line=dict(color="#D85A30", width=2), secondary_y=True)
        fig.update_yaxes(title_text=sec_label, secondary_y=True)
    fig.update_xaxes(title_text=xlabel)
    fig.update_layout(height=420, margin=dict(t=30, b=10, l=10, r=10),
                      legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1.0))
    return fig


def heatmap_2d_fig(df, keyx, keyy, xlabel, ylabel, kpi_col, kpi_label):
    piv = df.pivot(index=keyy, columns=keyx, values=kpi_col)
    fig = go.Figure(go.Heatmap(
        z=piv.values, x=list(piv.columns), y=list(piv.index),
        colorscale="YlGn", colorbar=dict(title=kpi_label),
        texttemplate="%{z:.3s}", textfont=dict(size=10),
        hovertemplate=f"{xlabel}=%{{x}}<br>{ylabel}=%{{y}}<br>{kpi_label}=%{{z:.1f}}<extra></extra>",
    ))
    fig.update_xaxes(title_text=xlabel, type="category")
    fig.update_yaxes(title_text=ylabel, type="category")
    fig.update_layout(height=460, margin=dict(t=30, b=10, l=10, r=10))
    return fig
