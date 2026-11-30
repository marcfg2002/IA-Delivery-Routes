"""
Simulador de rutas de IA DELIVERY SL.

Muestra los pedidos pendientes sobre el mapa, permite fijar los parámetros de
la flota y enseña el análisis y la calidad de los datos. El cálculo de rutas se
conectará cuando esté el optimizador (src/ia_delivery/optimizador.py).

Regla de clase: el dashboard no hace ingeniería de datos. Solo lee la capa Gold
(data/gold, generada con `python -m ia_delivery.gold`) y la dibuja.

Ejecutar desde la raíz del proyecto:
    streamlit run app/app.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(APP_DIR))

from ia_delivery.data import MATARO_LAT, MATARO_LON  # noqa: E402
from ia_delivery.gold import TablaGold, leer_gold  # noqa: E402
from animaciones import (  # noqa: E402
    CSS_ANIMACIONES,
    RECORRIDO_HTML,
    cifra_animada,
    clase_franja,
    css_mapa,
    estado_animacion,
)
from formato import miles  # noqa: E402
from mapa3d import VistaMapa, mapa_3d  # noqa: E402
from paleta import CADUCIDAD, HIELO, LINEA, PETROLEO, RUTA, FranjaDistancia  # noqa: E402
from pestanas import pestana_analisis, pestana_calidad  # noqa: E402

st.set_page_config(page_title="Planificador de rutas · IA DELIVERY", page_icon="🚚", layout="wide")

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Archivo:wght@500;700;800&family=Public+Sans:wght@400;500;600&display=swap');

html, body, [class*="css"], .stMarkdown, .stText, p, label, input, button {{
    font-family: 'Public Sans', sans-serif;
}}
h1, h2, h3, h4, .titular {{ font-family: 'Archivo', sans-serif; letter-spacing: -0.01em; }}
.block-container {{ padding-top: 2.2rem; max-width: 1280px; }}

/* Cabecera */
.cabecera {{ display: flex; align-items: flex-end; justify-content: space-between; gap: 1rem; flex-wrap: wrap; }}
.cabecera h1 {{ font-size: 2.6rem; font-weight: 800; color: {PETROLEO}; margin: 0; padding: 0; line-height: 1.05; }}
.cabecera p {{ color: #4E6A70; margin: .35rem 0 0; font-size: 1rem; }}
.sello {{ border: 1.5px solid {PETROLEO}; border-radius: 999px; padding: .3rem .8rem;
          font-size: .85rem; color: {PETROLEO}; white-space: nowrap; }}

/* Tira de expedición: las cifras como paradas de una ruta */
.tira {{ position: relative; display: grid; grid-template-columns: repeat(5, 1fr);
         margin: 2rem 0 1.6rem; }}
.tira::before {{ content: ""; position: absolute; left: 10%; right: 10%; top: 13px;
                 border-top: 3px dashed {RUTA}; }}
.parada {{ position: relative; text-align: center; padding: 0 .5rem; }}
.parada .punto {{ width: 22px; height: 22px; border-radius: 50%; margin: 3px auto .7rem;
                  background: {HIELO}; border: 4px solid {RUTA}; position: relative; z-index: 1; box-sizing: border-box; }}
.parada.origen .punto {{ background: {PETROLEO}; border-color: {PETROLEO}; width: 28px; height: 28px; margin-top: 0;
                         border-radius: 4px; transform: rotate(45deg) scale(.8); }}
.parada .valor {{ font-family: 'Archivo', sans-serif; font-weight: 800; font-size: 2rem;
                  color: {PETROLEO}; line-height: 1; }}
.parada .que {{ color: #4E6A70; font-size: .9rem; margin-top: .3rem; }}
.parada.final .valor {{ color: {RUTA}; }}
.parada.final .punto {{ background: {RUTA}; }}
.parada .nota {{ color: #7A9196; font-size: .78rem; margin-top: .15rem; }}
@media (max-width: 760px) {{
  .tira {{ grid-template-columns: repeat(2, 1fr); row-gap: 1.4rem; }}
  .tira::before {{ display: none; }}
}}

/* Barra lateral */
section[data-testid="stSidebar"] {{ background: {PETROLEO}; }}
section[data-testid="stSidebar"] p, section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] .lateral-titulo, section[data-testid="stSidebar"] .lateral-texto {{ color: #E8F1F2; }}
section[data-testid="stSidebar"] .stButton button {{
    background: {RUTA}; border: none; color: white; font-weight: 600; padding: .65rem 1rem; }}
section[data-testid="stSidebar"] .stButton button:hover {{ background: #0B6870; color: white; }}
section[data-testid="stSidebar"] .stButton button p {{ color: white; }}
.lateral-titulo {{ font-family: 'Archivo', sans-serif; font-weight: 700; font-size: 1.3rem; margin-bottom: .2rem; }}
.lateral-texto {{ font-size: .88rem; opacity: .8; margin-bottom: 1.2rem; }}

/* Pestañas */
.stTabs [data-baseweb="tab-list"] {{ gap: 1.6rem; border-bottom: 1px solid {LINEA}; }}
.stTabs [data-baseweb="tab"] p {{ font-family: 'Archivo', sans-serif; font-weight: 700; font-size: 1rem; }}

/* Selectores en píldoras (vista del mapa y coeficiente de correlación) */
.st-key-vista_mapa [role="radiogroup"], .st-key-metodo_correlacion [role="radiogroup"] {{ gap: .45rem; }}
.st-key-vista_mapa [data-testid="stRadioOption"], .st-key-metodo_correlacion [data-testid="stRadioOption"] {{
    border: 1.5px solid {LINEA}; border-radius: 999px; padding: .3rem .9rem; margin: 0; background: white;
    cursor: pointer; transition: transform .15s ease; }}
.st-key-vista_mapa [data-testid="stRadioOption"] > div > div:first-child,
.st-key-metodo_correlacion [data-testid="stRadioOption"] > div > div:first-child {{ display: none; }}
.st-key-vista_mapa [data-testid="stRadioOption"]:hover,
.st-key-metodo_correlacion [data-testid="stRadioOption"]:hover {{ transform: translateY(-1px); }}
.st-key-vista_mapa [data-testid="stRadioOption"]:has(input:checked),
.st-key-metodo_correlacion [data-testid="stRadioOption"]:has(input:checked) {{
    background: {RUTA}; border-color: {RUTA}; }}
.st-key-vista_mapa [data-testid="stRadioOption"]:has(input:checked) p,
.st-key-metodo_correlacion [data-testid="stRadioOption"]:has(input:checked) p {{ color: white; font-weight: 600; }}

/* Leyenda del mapa */
.leyenda {{ display: flex; gap: 1.2rem; flex-wrap: wrap; font-size: .85rem; color: #4E6A70; margin: .2rem 0 .8rem; }}
.leyenda span {{ display: inline-flex; align-items: center; gap: .4rem; }}
.leyenda i {{ width: 12px; height: 12px; border-radius: 50%; display: inline-block; }}

/* Aviso de caducidad */
.caducidad {{ border-left: 4px solid {CADUCIDAD}; background: #FFF8E6; padding: .8rem 1rem;
              border-radius: 0 6px 6px 0; font-size: .92rem; color: #5A4300; margin-top: 1rem; max-width: 70ch; }}
.como {{ max-width: 70ch; }}

/* Recuadro de conclusión (análisis y calidad de datos) */
.recuadro {{ border-left: 4px solid {RUTA}; background: #E6F2F3; padding: .8rem 1rem; border-radius: 0 6px 6px 0;
             font-size: .92rem; color: {PETROLEO}; margin-top: 1rem; max-width: 85ch; }}

:focus-visible {{ outline: 2px solid {CADUCIDAD} !important; outline-offset: 2px; }}
</style>
"""


# --- Datos -----------------------------------------------------------------
@st.cache_data
def cargar(nombre_tabla: str) -> pd.DataFrame:
    """Lee una tabla Gold ya preparada: pedidos, calidad, outliers o correlaciones."""
    return leer_gold(TablaGold(nombre_tabla))


def cota_inferior_camiones(unidades_totales: float, capacidad: float) -> int:
    """Mínimo de viajes por capacidad, sin tener en cuenta distancias ni caducidad."""
    return math.ceil(unidades_totales / capacidad)


def crear_mapa(pedidos: pd.DataFrame, velocidad: float) -> folium.Map:
    mapa = folium.Map(location=[40.3, -2.6], zoom_start=6, tiles=None)
    folium.TileLayer("OpenStreetMap", name="Mapa").add_to(mapa)
    # Fondo en grises para que destaquen los pedidos
    mapa.get_root().header.add_child(folium.Element(
        "<style>.leaflet-tile-pane{filter:grayscale(1) brightness(1.08) contrast(.85) opacity(.8);}</style>"))
    # Animaciones: los pedidos brotan en oleadas por distancia y Mataró late
    mapa.get_root().header.add_child(folium.Element(css_mapa()))

    # Mataró: un rombo petróleo, distinto de los pedidos, con una onda que late
    folium.Marker(
        [MATARO_LAT, MATARO_LON],
        tooltip="Sede de IA DELIVERY SL (Mataró)",
        icon=folium.DivIcon(
            icon_size=(22, 22), icon_anchor=(11, 11),
            html=('<div class="sede"><span class="onda"></span>'
                  f'<div style="width:16px;height:16px;background:{PETROLEO};transform:rotate(45deg);'
                  f'border:3px solid white;box-shadow:0 0 0 2px {PETROLEO};"></div></div>'),
        ),
    ).add_to(mapa)

    u_min, u_max = pedidos["Unidades"].min(), pedidos["Unidades"].max()
    for p in pedidos.sort_values("DistanciaKm", ascending=False).itertuples():
        radio = 5 + 7 * (p.Unidades - u_min) / (u_max - u_min)  # tamaño según unidades
        franja = FranjaDistancia.de(p.DistanciaKm)
        folium.CircleMarker(
            [p.Latitud, p.Longitud], radius=radio, color="white", weight=1.5,
            fill=True, fill_color=franja.color, fill_opacity=0.9, className=clase_franja(franja),
            tooltip=folium.Tooltip(
                f"<b>Pedido {p.IdPedido}</b>, {p.Provincia}<br>"
                f"{miles(p.Unidades)} unidades<br>"
                f"{p.DistanciaKm:.0f} km, {p.DistanciaKm / velocidad:.1f} h de ida"),
        ).add_to(mapa)
    return mapa


st.markdown(CSS, unsafe_allow_html=True)
st.markdown(CSS_ANIMACIONES, unsafe_allow_html=True)

# --- Barra lateral: la flota ---------------------------------------------------
with st.sidebar:
    st.markdown('<div class="lateral-titulo">Tu flota</div>'
                '<div class="lateral-texto">Todos los camiones son iguales. Cambia los valores y '
                'el resto de la página se recalcula.</div>', unsafe_allow_html=True)
    capacidad = st.number_input("Capacidad por camión (unidades)", min_value=1000, max_value=100000,
                                value=20000, step=1000,
                                help="Número de productos que caben en un camión.")
    velocidad = st.number_input("Velocidad media (km/h)", min_value=30, max_value=120, value=80, step=5)
    coste_km = st.number_input("Coste por kilómetro (€)", min_value=0.10, max_value=10.0, value=1.20,
                               step=0.05, format="%.2f")
    st.write("")
    calcular = st.button("Calcular rutas", type="primary", width="stretch")

# --- Cabecera y tira de expedición --------------------------------------------
try:
    pedidos = cargar(TablaGold.PEDIDOS.value)
except FileNotFoundError as error:
    st.error(f"Los datos del simulador no están preparados. {error}")
    st.stop()
unidades = pedidos["Unidades"].sum()
minimo = cota_inferior_camiones(unidades, capacidad)

st.markdown(
    '<div class="cabecera"><div><h1>Planificador de rutas</h1>'
    '<p>Reparto de los pedidos pendientes de IA DELIVERY desde Mataró, antes de que caduquen.</p></div>'
    f'<div class="sello">{len(pedidos)} pedidos del {pedidos["FechaPedido"].min():%d/%m/%Y}</div></div>',
    unsafe_allow_html=True)

# Entrada animada solo la primera vez; después solo se anima el mínimo si cambia
entrada, clase_cambio = estado_animacion(st.session_state, minimo)
st.markdown(
    f'<div class="{"tira intro" if entrada else "tira"}">'
    '<div class="parada origen"><div class="punto"></div><div class="valor">Mataró</div>'
    '<div class="que">salida de todos los camiones</div></div>'
    f'<div class="parada"><div class="punto"></div><div class="valor">{cifra_animada(len(pedidos))}</div>'
    '<div class="que">pedidos pendientes</div></div>'
    f'<div class="parada"><div class="punto"></div>'
    f'<div class="valor">{cifra_animada(pedidos["IdDestino"].nunique())}</div>'
    '<div class="que">destinos en España</div></div>'
    f'<div class="parada"><div class="punto"></div><div class="valor">{cifra_animada(int(unidades))}</div>'
    '<div class="que">unidades a repartir</div></div>'
    f'<div class="{f"parada final {clase_cambio}".strip()}"><div class="punto"></div>'
    f'<div class="valor">{cifra_animada(minimo)}</div>'
    '<div class="que">camiones como mínimo</div>'
    f'<div class="nota">con {miles(capacidad)} unidades por camión</div></div>'
    f'{RECORRIDO_HTML if entrada else ""}'
    '</div>',
    unsafe_allow_html=True)

if calcular:
    st.info("El cálculo de rutas todavía no está conectado. Cuando lo esté, aquí verás la ruta de cada camión.")

# --- Pestañas ------------------------------------------------------------------
tab_mapa, tab_pedidos, tab_analisis, tab_calidad, tab_como = st.tabs(
    ["Mapa", "Pedidos", "Análisis", "Calidad de datos", "Cómo funciona"])

with tab_mapa:
    vista = st.radio("Vista del mapa", list(VistaMapa), key="vista_mapa", format_func=lambda v: v.etiqueta,
                     horizontal=True, label_visibility="collapsed")
    tres_d = vista is VistaMapa.TRES_D
    leyenda = "".join(
        f'<span><i style="background:{franja.color}"></i>{franja.etiqueta}</span>' for franja in FranjaDistancia)
    tamano = ("La altura de cada columna indica las unidades del destino y el grosor del arco, las del pedido."
              if tres_d else "El tamaño del punto indica las unidades del pedido.")
    st.markdown(f'<div class="leyenda">{leyenda}<span>{tamano}</span></div>', unsafe_allow_html=True)
    if tres_d:
        st.pydeck_chart(mapa_3d(pedidos, velocidad), height=560, width="stretch")
        st.caption("Arrastra para moverte y usa la rueda para acercarte; con el botón derecho (o Ctrl + arrastrar) "
                   "giras e inclinas la vista. Los arcos son trayectos directos desde Mataró: cuando esté el "
                   "optimizador, serán las rutas de cada camión.")
    else:
        st_folium(crear_mapa(pedidos, velocidad), height=560, use_container_width=True, returned_objects=[])

with tab_pedidos:
    tabla = pedidos.assign(
        HorasIda=(pedidos["DistanciaKm"] / velocidad).round(1),
        CosteIdaVuelta=(2 * pedidos["DistanciaKm"] * coste_km).round(0),
    )[["IdPedido", "Provincia", "Unidades", "DistanciaKm", "HorasIda", "CosteIdaVuelta", "MargenJITDias"]]
    st.dataframe(
        tabla.sort_values("DistanciaKm", ascending=False), hide_index=True, height=560,
        width="stretch",
        column_config={
            "IdPedido": st.column_config.NumberColumn("Pedido", format="%d"),
            "Unidades": st.column_config.ProgressColumn(
                "Unidades", format="%d", min_value=0, max_value=int(tabla["Unidades"].max())),
            "DistanciaKm": st.column_config.ProgressColumn(
                "Distancia a Mataró (km)", format="%.0f", min_value=0,
                max_value=float(tabla["DistanciaKm"].max())),
            "HorasIda": st.column_config.NumberColumn("Horas de ida", format="%.1f h"),
            "CosteIdaVuelta": st.column_config.NumberColumn("Ida y vuelta (€)", format="%.0f €",
                                                            help="Si el pedido fuera solo en un camión"),
            "MargenJITDias": st.column_config.NumberColumn("Días hasta caducar", format="%d días"),
        },
    )

with tab_analisis:
    pestana_analisis(pedidos, cargar(TablaGold.CORRELACIONES.value))

with tab_calidad:
    pestana_calidad(cargar(TablaGold.CALIDAD.value), cargar(TablaGold.OUTLIERS.value))

with tab_como:
    st.markdown(
        '<div class="como">\n\n'
        "#### Qué estás viendo\n"
        "Cada punto del mapa es un destino con pedidos pendientes. Todos salen de la sede de Mataró, "
        "y cada pedido tiene que ir entero en un solo camión.\n\n"
        "#### El mínimo de camiones\n"
        "Es la cuenta más sencilla: las unidades de todos los pedidos entre la capacidad de un camión. "
        "El número real será mayor, porque además hay que respetar las distancias y la caducidad.\n\n"
        "#### Qué falta\n"
        "El botón *Calcular rutas* conectará con el optimizador, que agrupará los pedidos en rutas y "
        "dirá cuántos camiones hacen falta de verdad.\n\n"
        "#### De dónde salen los datos\n"
        "Los datos se organizan en tres capas, de lo más crudo a lo más útil:\n\n"
        "- **Bronze** (`data/raw`): el script SQL original de la base de datos, que nunca se modifica.\n"
        "- **Silver** (`data/processed`): una tabla limpia por cada tabla de la base de datos.\n"
        "- **Gold** (`data/gold`): lo que usa esta página, ya calculado (pedidos, calidad de datos, "
        "outliers y correlaciones). La página solo lee y dibuja: no prepara datos al abrirse.\n\n</div>",
        unsafe_allow_html=True)
    st.markdown(
        '<div class="caducidad">Todos los pedidos llevan productos que caducan a los 7 días. '
        'Por eso la fabricación se planifica para que todo termine a la vez y el camión salga con '
        '7 días de margen para llegar a su destino.</div>', unsafe_allow_html=True)
