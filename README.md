# 🔋 The JayGol — Analyse énergétique résidentielle

Outil d'analyse pour évaluer la transformation d'une maison en **autoproductrice
d'énergie** (solaire · éolien · batterie). Pensé pour le Québec (tarifs
Hydro-Québec) mais fonctionne **partout dans le monde** — la météo vient
d'Open-Meteo (mondial, gratuit, sans clé API).

## Fonctionnalités

- **Moteur physique** : production solaire (irradiance sur plan incliné, pertes
  décomposées par étage, écrêtage onduleur), éolien (courbe de puissance +
  correction de hauteur de mât), batterie (charge/décharge, limite de puissance).
- **Consommation** : profils horaires semaine / week-end, échelle ajustable, import CSV.
- **Économie** : tarif Hydro-Québec (achat), revente du surplus (prix du marché
  ou mesurage net), coût d'installation, retour sur investissement (payback), VAN.
- **Interface Streamlit** (locale, rien en ligne) :
  - **⚙️ Configuration & Test** — réglages → schéma unifilaire dynamique (avec les
    pertes à chaque étage) + graphiques (bilan mensuel, journée moyenne, économie).
  - **📊 Étude paramétrique** — balayage 1D (courbe) et carte de chaleur 2D.
  - 💾 Sauvegarde / chargement de **scénarios** (JSON, partageables via git).

## Installation

Prérequis : **Python 3.12**.

```bash
git clone https://github.com/LeBongol/LeJayGol.git
cd LeJayGol
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

## Lancer l'interface

```bash
.venv/bin/python -m streamlit run streamlit_app.py
```

L'application s'ouvre dans le navigateur sur http://localhost:8501. **Tout tourne
en local** — aucune donnée ne quitte ta machine.

*(Analyse en ligne de commande, optionnelle : `.venv/bin/python main.py`)*

## Structure du projet

```
lecode/            moteur (pur, indépendant de l'interface)
  config.py          dataclasses de configuration
  weather.py         météo Open-Meteo (mondiale)
  geocoding.py       recherche de ville par nom
  production.py      production solaire + éolienne
  consumption.py     profil de consommation
  battery.py         simulation de la batterie
  economics.py       tarifs, revente, payback, VAN
  flows.py           énergie / pertes par étage (pour le schéma)
  engine.py          orchestration + étude paramétrique
  serialization.py   scénarios JSON
app/               couche interface (widgets, graphiques, schéma, balayages)
pages/             pages Streamlit (Configuration, Étude paramétrique)
streamlit_app.py   point d'entrée de l'interface
main.py            point d'entrée en ligne de commande
scenarios/         scénarios sauvegardés (JSON)
data/              exemples (profil de consommation CSV)
```

## Notes

- Les tarifs par défaut (≈ Tarif D d'Hydro-Québec) sont à vérifier sur le tarif
  courant et se modifient dans `lecode/config.py` (ou par scénario).
- Pour un autre pays : choisir « Rechercher une ville (monde) » dans l'interface
  et ajuster les tarifs/devise.
- Outil d'**estimation** à but d'analyse — pas un dimensionnement d'ingénierie certifié.
