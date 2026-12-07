"""
Simulador de rutas de IA DELIVERY SL.

Muestra los pedidos pendientes sobre el mapa, permite fijar los parámetros de
la flota, calcula las rutas con el optimizador (src/ia_delivery/optimizador.py) y
enseña el análisis y la calidad de los datos. Las distancias son por carretera (OSRM).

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
from ia_delivery.gold import TablaGold, leer_gold, leer_matriz_carretera  # noqa: E402
from ia_delivery.optimizador import COSTE_KM, HORAS_CONDUCCION_DIA, PlanRutas, resolver  # noqa: E402
from ia_delivery.planes import clave, con_coste, leer_planes  # noqa: E402
from ia_delivery.combustible import (CONSUMO_L_100KM, OTROS_COSTES_KM, coste_km as coste_con_gasoleo,  # noqa: E402
                                     precio_gasoleo)
from ia_delivery.trazados import indice_tramos, trazado_viaje  # noqa: E402
from ia_delivery.viajes import HORAS_POR_DIA, horas_reales  # noqa: E402
from animaciones import (  # noqa: E402
    CSS_ANIMACIONES,
    RECORRIDO_HTML,
    cifra_animada,
    clase_franja,
    css_mapa,
    estado_animacion,
)
from formato import decimal, miles  # noqa: E402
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

/* Selector del coeficiente de correlación en píldoras */
.st-key-metodo_correlacion [role="radiogroup"] {{ gap: .45rem; }}
.st-key-metodo_correlacion [data-testid="stRadioOption"] {{
    border: 1.5px solid {LINEA}; border-radius: 999px; padding: .3rem .9rem; margin: 0; background: white;
    cursor: pointer; transition: transform .15s ease; }}
.st-key-metodo_correlacion [data-testid="stRadioOption"] > div > div:first-child {{ display: none; }}
.st-key-metodo_correlacion [data-testid="stRadioOption"]:hover {{ transform: translateY(-1px); }}
.st-key-metodo_correlacion [data-testid="stRadioOption"]:has(input:checked) {{ background: {RUTA}; border-color: {RUTA}; }}
.st-key-metodo_correlacion [data-testid="stRadioOption"]:has(input:checked) p {{ color: white; font-weight: 600; }}

/* Leyenda del mapa */
.leyenda {{ display: flex; gap: 1.2rem; flex-wrap: wrap; font-size: .85rem; color: #4E6A70; margin: .2rem 0 .8rem; }}
.leyenda span {{ display: inline-flex; align-items: center; gap: .4rem; }}
.leyenda i {{ width: 12px; height: 12px; border-radius: 50%; display: inline-block; }}

/* Resultado del plan */
.plan {{ display: flex; flex-wrap: wrap; gap: 2.4rem; align-items: baseline; border: 1.5px solid {RUTA};
         border-radius: 8px; padding: 1rem 1.4rem; margin: 0 0 1.4rem; background: white; }}
.plan .cifra {{ font-family: 'Archivo', sans-serif; font-weight: 800; font-size: 1.7rem; color: {PETROLEO}; line-height: 1; }}
.plan .cifra.ruta {{ color: {RUTA}; }}
.plan .que {{ color: #4E6A70; font-size: .85rem; margin-top: .25rem; }}
.plan .estado {{ flex-basis: 100%; font-size: .9rem; color: {PETROLEO}; margin-top: -.6rem; }}
.plan.viejo {{ border-style: dashed; opacity: .6; }}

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


@st.cache_resource(show_spinner=False)
def planes_guardados() -> dict:
    """Planes ya calculados para los valores por defecto (`python -m ia_delivery.planes`)."""
    return leer_planes()


@st.cache_data(ttl=3600, show_spinner=False)
def gasoleo_hoy():
    """Precio del gasóleo A de hoy (o el último guardado). Se vuelve a consultar cada hora."""
    return precio_gasoleo()


@st.cache_data(show_spinner=False)
def _plan_rutas(capacidad: int, velocidad: float, espera: float) -> PlanRutas:
    """Las rutas no dependen del coste por km (OR-Tools minimiza camiones y km), así que se
    calculan una vez con COSTE_KM y luego se pone el coste. Con los valores por defecto se usa el
    plan guardado (en Render, con poca CPU, calcularlo en directo a veces da un camión más)."""
    guardado = planes_guardados().get(clave(capacidad, velocidad, COSTE_KM, espera))
    if guardado is not None:
        return guardado
    return resolver(cargar(TablaGold.PEDIDOS.value), capacidad, velocidad_kmh=velocidad,
                    coste_km=COSTE_KM, espera_max_horas=espera, matriz_km=leer_matriz_carretera())


def planificar(capacidad: int, velocidad: float, coste_km: float, espera: float) -> PlanRutas:
    """Plan de rutas con la flota mínima y su coste. En caché: los mismos valores no se recalculan."""
    return con_coste(_plan_rutas(capacidad, velocidad, espera), coste_km)


def tabla_rutas(plan: PlanRutas, pedidos: pd.DataFrame, capacidad: int) -> pd.DataFrame:
    """Una fila por viaje: camión, salida, paradas, carga y lo que le sobra a la entrega más justa."""
    por_id = pedidos.set_index("IdPedido")
    listo_h = (por_id["FechaListo"] - por_id["FechaListo"].min()).dt.total_seconds() / 3600
    filas = []
    for ruta in plan.rutas:
        provincias = [str(por_id.at[p, "Provincia"]) for p in ruta.paradas]
        # Horas de reloj (con los descansos del tacógrafo) que le sobran a cada entrega antes de caducar
        holgura = min(
            listo_h[p] + por_id.at[p, "MargenJITDias"] * HORAS_POR_DIA
            - (ruta.salida_h + horas_reales(h, HORAS_CONDUCCION_DIA))
            for p, h in zip(ruta.paradas, ruta.horas_llegada))
        filas.append({
            "Camion": ruta.camion, "Viaje": ruta.viaje, "Salida": round(ruta.salida_h, 1),
            "Recorrido": " → ".join(dict.fromkeys(provincias)),
            "Pedidos": len(ruta.paradas), "Unidades": ruta.unidades,
            "Carga": round(100 * ruta.unidades / capacidad), "Km": round(ruta.km),
            "Horas": round(ruta.horas, 1), "Coste": round(ruta.coste), "Holgura": round(holgura, 1),
        })
    return pd.DataFrame(filas)


@st.cache_resource(show_spinner=False)
def tramos_guardados() -> dict:
    """Tramos por carretera de la capa Gold: {(desde, hasta): geometría}."""
    return indice_tramos(cargar(TablaGold.TRAMOS_CARRETERA.value))


@st.cache_data(show_spinner=False)
def trazados_viajes(etiquetas: tuple, viajes: tuple) -> list:
    """Trazado por carretera de cada viaje, juntando los tramos guardados (y pidiendo a OSRM
    solo los que falten). En caché: el mismo plan no se vuelve a montar."""
    tramos = tramos_guardados()
    return [trazado_viaje(e, v, tramos) for e, v in zip(etiquetas, viajes)]


def viajes_del_plan(plan: PlanRutas, pedidos: pd.DataFrame) -> tuple[tuple, tuple]:
    """De cada viaje: las etiquetas (Mataró, IdDestino de cada parada, Mataró) y sus (lat, lon)."""
    por_id = pedidos.set_index("IdPedido")
    sede = (MATARO_LAT, MATARO_LON)
    etiquetas = tuple(("Mataró", *(int(por_id.at[p, "IdDestino"]) for p in ruta.paradas), "Mataró")
                      for ruta in plan.rutas)
    viajes = tuple((sede, *((float(por_id.at[p, "Latitud"]), float(por_id.at[p, "Longitud"]))
                            for p in ruta.paradas), sede) for ruta in plan.rutas)
    return etiquetas, viajes


def crear_mapa(pedidos: pd.DataFrame, velocidad: float, plan: PlanRutas | None = None,
               formas: list | None = None) -> folium.Map:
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

    # Las rutas van debajo de los puntos y siguen las carreteras (tramos de OSRM guardados).
    # Un viaje con algún tramo en línea recta (sin trazado) se dibuja discontinuo.
    if plan is not None:
        _, viajes = viajes_del_plan(plan, pedidos)
        formas = formas or [(list(v), len(v) - 1) for v in viajes]
        for ruta, (forma, rectos) in zip(plan.rutas, formas):
            folium.PolyLine(
                forma, color=RUTA, weight=2.5, opacity=0.6,
                dash_array="6 6" if rectos else None,
                tooltip=(f"<b>Camión {ruta.camion}, viaje {ruta.viaje}</b><br>{len(ruta.paradas)} pedidos, "
                         f"{miles(ruta.unidades)} unidades<br>{ruta.km:.0f} km, {ruta.horas:.1f} h"),
            ).add_to(mapa)

    u_min, u_max = pedidos["Unidades"].min(), pedidos["Unidades"].max()
    for p in pedidos.sort_values("CarreteraKm", ascending=False).itertuples():
        radio = 5 + 7 * (p.Unidades - u_min) / (u_max - u_min)  # tamaño según unidades
        franja = FranjaDistancia.de(p.CarreteraKm)
        folium.CircleMarker(
            [p.Latitud, p.Longitud], radius=radio, color="white", weight=1.5,
            fill=True, fill_color=franja.color, fill_opacity=0.9, className=clase_franja(franja),
            tooltip=folium.Tooltip(
                f"<b>Pedido {p.IdPedido}</b>, {p.Provincia}<br>"
                f"{miles(p.Unidades)} unidades<br>"
                f"{p.CarreteraKm:.0f} km por carretera, {p.CarreteraKm / velocidad:.1f} h de ida"),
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
    modo_coste = st.radio("Coste por kilómetro", ["Con el gasóleo de hoy", "Fijo"], horizontal=True,
                          help="Con el gasóleo de hoy: otros costes por km + consumo × precio del gasóleo A "
                               "(mediana de todas las gasolineras de España, datos del Ministerio).")
    if modo_coste == "Fijo":
        coste_km = st.number_input("Coste por kilómetro (€)", min_value=0.10, max_value=10.0, value=COSTE_KM,
                                   step=0.05, format="%.2f")
    else:
        consumo = st.number_input("Consumo (L/100 km)", min_value=10.0, max_value=60.0, value=CONSUMO_L_100KM,
                                  step=1.0, format="%.0f")
        otros = st.number_input("Otros costes por km (€)", min_value=0.0, max_value=5.0, value=OTROS_COSTES_KM,
                                step=0.05, format="%.2f",
                                help="Conductor, peajes, mantenimiento, seguros… (Observatorio de Costes del "
                                     "Transporte, enero 2025: 1,55 €/km cargado, el 29,7 % combustible).")
        try:
            with st.spinner("Consultando el precio del gasóleo…"):
                gasoleo = gasoleo_hoy()
        except FileNotFoundError:
            gasoleo = None
        if gasoleo is None:
            st.warning("No hay precio del gasóleo: se usa el coste fijo.")
            coste_km = COSTE_KM
        else:
            coste_km = round(coste_con_gasoleo(gasoleo.eur_litro, consumo, otros), 2)
            dia = gasoleo.fecha.split(" ")[0]
            origen = f"hoy, {dia}" if gasoleo.en_directo else f"último guardado, del {dia}"
            st.markdown(
                f'<div class="lateral-texto gasoleo">Gasóleo A: <b>{decimal(gasoleo.eur_litro, 3)} €/L</b> '
                f'({origen}; mediana de {miles(gasoleo.gasolineras)} gasolineras).<br>'
                f'Coste: <b>{decimal(coste_km)} €/km</b>.</div>',
                unsafe_allow_html=True)
    st.write("")
    espera = st.select_slider(
        "Espera máxima de un pedido en Mataró", options=[0, 12, 24, 48], value=0,
        format_func=lambda h: f"{h} h",
        help="Cuánto puede esperar un pedido ya listo a que vuelva un camión para salir. Con 0 h cada "
             "camión hace un solo viaje; si se permite esperar, un camión puede repetir y hacen falta "
             "menos, pero las entregas llegan más tarde (siempre antes de caducar).")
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
    f'<div class="nota">con {miles(capacidad)} unidades y un viaje por camión</div></div>'
    f'{RECORRIDO_HTML if entrada else ""}'
    '</div>',
    unsafe_allow_html=True)

# --- Plan de rutas ---------------------------------------------------------------
parametros = (int(capacidad), float(velocidad), float(coste_km), float(espera))
if calcular:
    with st.spinner("Buscando la flota mínima y las rutas. Tarda alrededor de medio minuto…"):
        st.session_state["plan"] = (parametros, planificar(*parametros))

plan, plan_actual = None, False
if "plan" in st.session_state:
    parametros_plan, plan = st.session_state["plan"]
    plan_actual = parametros_plan == parametros
    sin_servir = len(plan.pedidos_sin_servir)
    estado = ("Todos los pedidos llegan antes de caducar." if not sin_servir else
              f"{sin_servir} pedidos no caben en un camión o no llegan a tiempo ni yendo solos.")
    if not plan_actual:
        estado = "Has cambiado la flota: pulsa «Calcular rutas» para rehacer el plan."
    st.markdown(
        f'<div class="{"plan" if plan_actual else "plan viejo"}">'
        f'<div><div class="cifra ruta">{plan.num_camiones}</div><div class="que">camiones necesarios</div></div>'
        f'<div><div class="cifra">{plan.num_viajes}</div><div class="que">viajes</div></div>'
        f'<div><div class="cifra">{miles(round(plan.km_totales))}</div><div class="que">km por carretera</div></div>'
        f'<div><div class="cifra">{miles(round(plan.coste_total))} €</div><div class="que">coste total</div></div>'
        f'<div><div class="cifra">{len(pedidos) - sin_servir}/{len(pedidos)}</div>'
        f'<div class="que">pedidos servidos</div></div>'
        f'<div class="estado">{estado}</div></div>',
        unsafe_allow_html=True)

# --- Pestañas ------------------------------------------------------------------
tab_mapa, tab_rutas, tab_pedidos, tab_analisis, tab_calidad, tab_como = st.tabs(
    ["Mapa", "Rutas", "Pedidos", "Análisis", "Calidad de datos", "Cómo funciona"])

with tab_mapa:
    leyenda = "".join(
        f'<span><i style="background:{franja.color}"></i>{franja.etiqueta}</span>' for franja in FranjaDistancia)
    formas = None
    nota_rutas = ""
    if plan_actual:
        with st.spinner("Dibujando las rutas por carretera…"):
            formas = trazados_viajes(*viajes_del_plan(plan, pedidos))
        sin_trazado = sum(rectos > 0 for _, rectos in formas)
        nota_rutas = ("<span>Las líneas son las rutas de cada camión por carretera.</span>" if not sin_trazado else
                      f"<span>Las líneas son las rutas de cada camión por carretera; {sin_trazado} con algún tramo "
                      "sin trazado van en discontinua.</span>")
    st.markdown(f'<div class="leyenda">{leyenda}<span>El tamaño del punto indica las unidades del pedido.'
                f'</span>{nota_rutas}</div>', unsafe_allow_html=True)
    st_folium(crear_mapa(pedidos, velocidad, plan if plan_actual else None, formas),
              height=560, use_container_width=True, returned_objects=[])

with tab_rutas:
    if not plan_actual:
        st.markdown("Pulsa **Calcular rutas** en la barra lateral para ver qué hace cada camión.")
    else:
        rutas = tabla_rutas(plan, pedidos, int(capacidad))
        st.dataframe(
            rutas, hide_index=True, height=560, width="stretch",
            column_config={
                "Camion": st.column_config.NumberColumn("Camión", format="%d"),
                "Viaje": st.column_config.NumberColumn("Viaje", format="%d"),
                "Salida": st.column_config.NumberColumn(
                    "Sale", format="+%.0f h", help="Horas desde que están listos los primeros pedidos."),
                "Recorrido": st.column_config.TextColumn("Recorrido desde Mataró", width="large"),
                "Pedidos": st.column_config.NumberColumn("Pedidos", format="%d"),
                "Unidades": None,
                "Carga": st.column_config.ProgressColumn("Carga", format="%d %%", min_value=0, max_value=100),
                "Km": st.column_config.NumberColumn("Km (ida y vuelta)", format="%d"),
                "Horas": st.column_config.NumberColumn("Horas de volante", format="%.1f h"),
                "Coste": st.column_config.NumberColumn("Coste", format="%d €"),
                "Holgura": st.column_config.NumberColumn(
                    "Margen hasta caducar", format="%.0f h",
                    help="Horas reales que le sobran a la entrega más justa del viaje antes de caducar, "
                         "contando la espera en Mataró y los descansos del tacógrafo (9 h al volante al día)."),
            },
        )

with tab_pedidos:
    tabla = pedidos.assign(
        HorasIda=(pedidos["CarreteraKm"] / velocidad).round(1),
        CosteIdaVuelta=(2 * pedidos["CarreteraKm"] * coste_km).round(0),
    )[["IdPedido", "Provincia", "Unidades", "CarreteraKm", "HorasIda", "CosteIdaVuelta", "MargenJITDias"]]
    st.dataframe(
        tabla.sort_values("CarreteraKm", ascending=False), hide_index=True, height=560,
        width="stretch",
        column_config={
            "IdPedido": st.column_config.NumberColumn("Pedido", format="%d"),
            "Unidades": st.column_config.ProgressColumn(
                "Unidades", format="%d", min_value=0, max_value=int(tabla["Unidades"].max())),
            "CarreteraKm": st.column_config.ProgressColumn(
                "Km por carretera desde Mataró", format="%.0f", min_value=0,
                max_value=float(tabla["CarreteraKm"].max())),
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
        "#### Calcular rutas\n"
        "El optimizador (OR-Tools) agrupa los pedidos en camiones y decide el orden de las paradas. "
        "Primero busca la flota más pequeña que respeta la capacidad y la caducidad, y después los "
        "menos kilómetros. Los km son reales por carretera (OSRM, sobre OpenStreetMap), y en el mapa "
        "cada ruta sigue las carreteras: OSRM busca el camino más corto entre paradas con Contraction "
        "Hierarchies, una versión acelerada del algoritmo de Dijkstra.\n\n"
        "Con **Espera máxima** decides cuánto puede esperar un pedido ya listo a que vuelva un camión. "
        "Con 0 h cada camión hace un viaje; si dejas esperar, un mismo camión puede hacer varios y hacen "
        "falta menos, a cambio de que algunas entregas lleguen más tarde (nunca caducadas).\n\n"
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
