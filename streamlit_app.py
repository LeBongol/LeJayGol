"""
The JayGol — interface d'analyse énergétique résidentielle.

Lancer depuis la racine du projet :
    streamlit run streamlit_app.py

Tout tourne en local (localhost) — rien n'est mis en ligne.
"""
import streamlit as st

st.set_page_config(
    page_title="The JayGol — Analyse énergétique",
    page_icon="🔋",
    layout="wide",
)

st.title("🔋 The JayGol — Analyse énergétique résidentielle")

st.markdown(
    """
Outil d'analyse pour évaluer la transformation d'une maison en autoproductrice
d'énergie (solaire · éolien · batterie), au Québec.

**Deux pages** (menu de gauche) :

- **⚙️ Configuration & Test** — règle une installation précise (ville, panneaux,
  éolienne, batterie, consommation, tarifs) et vois immédiatement l'autosuffisance,
  les économies et le retour sur investissement.
- **📊 Étude paramétrique** — fais varier un ou deux paramètres (taille des panneaux,
  capacité de la batterie…) pour voir leur impact et trouver le meilleur compromis.

---
*Local et privé : aucune donnée ne quitte ta machine. Partage avec ton partenaire
via `git pull` puis `streamlit run streamlit_app.py`.*
    """
)
