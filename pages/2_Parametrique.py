"""
Page 2 — Étude paramétrique.

La sidebar fixe la configuration de base ; on fait varier un paramètre (balayage
1D, courbe) ou deux (carte de chaleur 2D) par-dessus, pour voir leur impact.
"""
import streamlit as st

from app.widgets import sidebar_config
from app.sweeps import (
    PARAM_OPTIONS, KPI_OPTIONS, values_for, run_grid,
    line_1d_fig, heatmap_2d_fig,
)

st.set_page_config(page_title="Étude paramétrique", page_icon="📊", layout="wide")
st.title("📊 Étude paramétrique")
st.caption("La sidebar fixe la configuration de base. On fait varier un ou deux "
           "paramètres par-dessus pour visualiser leur impact.")

base = sidebar_config()
param_names = list(PARAM_OPTIONS)
kpi_names = list(KPI_OPTIONS)


# ── Balayage 1D ───────────────────────────────────────────────────────────────
st.markdown("### Balayage 1D — impact d'un paramètre")
c = st.columns([2, 3, 1])
var1 = c[0].selectbox("Paramètre à varier", param_names, key="v1")
s1 = PARAM_OPTIONS[var1]
lo1, hi1 = c[1].slider("Plage", s1["lo"], s1["hi"], (s1["dlo"], s1["dhi"]),
                       step=s1["step"], key="r1")
pts1 = c[2].number_input("Points", 3, 25, 11, key="p1")

k = st.columns(2)
prim = k[0].selectbox("Indicateur principal", kpi_names, index=0, key="kp1")
sec = k[1].selectbox("Indicateur secondaire", ["(aucun)"] + kpi_names, index=0, key="ks1")

df1 = run_grid(base, {s1["key"]: values_for(lo1, hi1, int(pts1))})
sec_col = None if sec == "(aucun)" else KPI_OPTIONS[sec]
sec_lab = None if sec == "(aucun)" else sec
st.plotly_chart(
    line_1d_fig(df1, s1["key"], var1, KPI_OPTIONS[prim], prim, sec_col, sec_lab),
    width="stretch",
)


# ── Carte de chaleur 2D ───────────────────────────────────────────────────────
st.markdown("### Carte de chaleur 2D — compromis entre deux paramètres")
cc = st.columns(2)
with cc[0]:
    varx = st.selectbox("Axe X", param_names, index=0, key="vx")
    sx = PARAM_OPTIONS[varx]
    lox, hix = st.slider("Plage X", sx["lo"], sx["hi"], (sx["dlo"], sx["dhi"]),
                         step=sx["step"], key="rx")
    ptsx = st.number_input("Points X", 2, 12, 7, key="px")
with cc[1]:
    default_y = param_names.index("Capacité batterie (kWh)")
    vary = st.selectbox("Axe Y", param_names, index=default_y, key="vy")
    sy = PARAM_OPTIONS[vary]
    loy, hiy = st.slider("Plage Y", sy["lo"], sy["hi"], (sy["dlo"], sy["dhi"]),
                         step=sy["step"], key="ry")
    ptsy = st.number_input("Points Y", 2, 12, 7, key="py")

kpi2 = st.selectbox("Indicateur (couleur)", kpi_names, index=0, key="kp2")

if sx["key"] == sy["key"]:
    st.warning("Choisis deux paramètres différents pour les axes X et Y.")
else:
    df2 = run_grid(base, {
        sx["key"]: values_for(lox, hix, int(ptsx)),
        sy["key"]: values_for(loy, hiy, int(ptsy)),
    })
    st.plotly_chart(
        heatmap_2d_fig(df2, sx["key"], sy["key"], varx, vary, KPI_OPTIONS[kpi2], kpi2),
        width="stretch",
    )
    with st.expander("Voir les données (tableau) + export CSV"):
        st.dataframe(df2, width="stretch")
        st.download_button("Télécharger en CSV", df2.to_csv(index=False).encode("utf-8"),
                           file_name="etude_parametrique.csv", mime="text/csv")
