"""
Simulador de rutas de IA DELIVERY SL.

Muestra los pedidos pendientes sobre el mapa, permite fijar los parámetros de
la flota, calcula las rutas con el optimizador (src/ia_delivery/optimizador.py) y
enseña el análisis y la calidad de los datos. Las distancias son por carretera (OSRM).

Regla de clase: el dashboard no hace ingeniería de datos. Solo lee la capa Gold
(data/gold, generada con `python -m ia_delivery.gold`) y la dibuja.

Idiomas: español, catalán e inglés (selector en la barra lateral; textos en idiomas.py).

Este archivo solo monta la página; cada parte está en su módulo:
    barra_lateral.py   flota, coste, espera y pedidos en CSV
    datos.py           lectura de la capa Gold, pedidos activos, gasóleo y planes
    cabecera.py        título, tira de expedición y resumen del plan
    mapa.py            mapa con los pedidos y las rutas por carretera
    pestanas_plan.py   pestañas Mapa, Rutas, Pedidos y Cómo funciona
    pestanas.py        pestañas Análisis y Calidad de datos
    estilos.py, animaciones.py, graficos.py, paleta.py, formato.py, idiomas.py

Ejecutar desde la raíz del proyecto:
    streamlit run app/app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(APP_DIR))

from animaciones import css_animaciones  # noqa: E402
from barra_lateral import barra_lateral  # noqa: E402
from cabecera import cabecera, plan_de_rutas  # noqa: E402
from datos import cargar, pedidos_activos  # noqa: E402
from estilos import CSS  # noqa: E402
from formato import separador_miles  # noqa: E402
from idiomas import CLAVE_IDIOMA, IDIOMA_POR_DEFECTO, IDIOMAS, t  # noqa: E402
from pestanas import pestana_analisis, pestana_calidad  # noqa: E402
from pestanas_plan import pestana_como, pestana_mapa, pestana_pedidos, pestana_rutas  # noqa: E402

from ia_delivery.gold import TablaGold  # noqa: E402

# Idioma: el de la sesión; la primera vez, el de la dirección (?lang=ca) o español
if CLAVE_IDIOMA not in st.session_state:
    pedido = st.query_params.get("lang", IDIOMA_POR_DEFECTO)
    st.session_state[CLAVE_IDIOMA] = pedido if pedido in IDIOMAS else IDIOMA_POR_DEFECTO

st.set_page_config(page_title=t("pagina.titulo"), page_icon="🚚", layout="wide")

st.markdown(CSS, unsafe_allow_html=True)
st.markdown(css_animaciones(separador_miles()), unsafe_allow_html=True)

flota = barra_lateral()

try:
    pedidos = pedidos_activos()
except FileNotFoundError as error:
    st.error(t("error.datos", error=error))
    st.stop()

cabecera(pedidos, flota.capacidad)
plan, plan_actual = plan_de_rutas(flota, pedidos)

tab_mapa, tab_rutas, tab_pedidos, tab_analisis, tab_calidad, tab_como = st.tabs(
    [t("tabs.mapa"), t("tabs.rutas"), t("tabs.pedidos"), t("tabs.analisis"), t("tabs.calidad"),
     t("tabs.como")])
with tab_mapa:
    pestana_mapa(plan, plan_actual, pedidos, flota.velocidad)
with tab_rutas:
    pestana_rutas(plan, plan_actual, pedidos, flota.capacidad)
with tab_pedidos:
    pestana_pedidos(pedidos, flota.velocidad, flota.coste_km)
with tab_analisis:
    pestana_analisis(pedidos, cargar(TablaGold.CORRELACIONES.value))
with tab_calidad:
    pestana_calidad(cargar(TablaGold.CALIDAD.value), cargar(TablaGold.OUTLIERS.value))
with tab_como:
    pestana_como()
