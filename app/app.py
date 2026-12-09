"""
Simulador de rutas de IA DELIVERY SL.

Muestra los pedidos pendientes sobre el mapa, permite fijar los parámetros de
la flota, calcula las rutas con el optimizador (src/ia_delivery/optimizador.py) y
enseña el análisis y la calidad de los datos. Las distancias son por carretera (OSRM).

Regla de clase: el dashboard no hace ingeniería de datos. Solo lee la capa Gold
(data/gold, generada con `python -m ia_delivery.gold`) y la dibuja.

Idiomas: español, catalán e inglés (selector en la barra lateral; textos en idiomas.py).

Ejecutar desde la raíz del proyecto:
    streamlit run app/app.py
"""
from __future__ import annotations

import hashlib
import math
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(APP_DIR))

from animaciones import (  # noqa: E402
    RECORRIDO_HTML,
    cifra_animada,
    clase_franja,
    css_animaciones,
    css_mapa,
    estado_animacion,
)
from formato import decimal, miles, separador_miles  # noqa: E402
from idiomas import CLAVE_IDIOMA, IDIOMA_POR_DEFECTO, IDIOMAS, t  # noqa: E402
from paleta import CADUCIDAD, HIELO, LINEA, PETROLEO, RUTA, FranjaDistancia  # noqa: E402
from pestanas import pestana_analisis, pestana_calidad  # noqa: E402

from ia_delivery.combustible import (  # noqa: E402
    CONSUMO_L_100KM,
    OTROS_COSTES_KM,
    precio_gasoleo,
)
from ia_delivery.combustible import coste_km as coste_con_gasoleo  # noqa: E402
from ia_delivery.data import MATARO_LAT, MATARO_LON, build_orders, haversine_km  # noqa: E402
from ia_delivery.distancias import ORIGEN_ETIQUETA  # noqa: E402
from ia_delivery.generador import GeneradorConfig, cargar_escenario, generar_dataset  # noqa: E402
from ia_delivery.gold import TablaGold, leer_gold, leer_matriz_carretera  # noqa: E402
from ia_delivery.optimizador import (  # noqa: E402
    COSTE_KM,
    HORAS_CONDUCCION_DIA,
    PlanRutas,
    TipoDistancia,
    resolver,
)
from ia_delivery.pedidos_csv import convertir_csv_pedidos  # noqa: E402
from ia_delivery.planes import clave, con_coste, leer_planes  # noqa: E402
from ia_delivery.trazados import indice_tramos, trazado_viaje  # noqa: E402
from ia_delivery.viajes import HORAS_POR_DIA, horas_reales  # noqa: E402

# Idioma: el de la sesión; la primera vez, el de la dirección (?lang=ca) o español
if CLAVE_IDIOMA not in st.session_state:
    pedido = st.query_params.get("lang", IDIOMA_POR_DEFECTO)
    st.session_state[CLAVE_IDIOMA] = pedido if pedido in IDIOMAS else IDIOMA_POR_DEFECTO

st.set_page_config(page_title=t("pagina.titulo"), page_icon="🚚", layout="wide")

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
                  background: {HIELO}; border: 4px solid {RUTA}; position: relative; z-index: 1;
                  box-sizing: border-box; }}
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
section[data-testid="stSidebar"] .stButton button,
section[data-testid="stSidebar"] [data-testid="stDownloadButton"] button {{
    background: {RUTA}; border: none; color: white; font-weight: 600; padding: .65rem 1rem; }}
section[data-testid="stSidebar"] .stButton button:hover,
section[data-testid="stSidebar"] [data-testid="stDownloadButton"] button:hover {{
    background: #0B6870; color: white; }}
section[data-testid="stSidebar"] .stButton button p,
section[data-testid="stSidebar"] [data-testid="stDownloadButton"] button p {{ color: white; }}
/* Bloque del CSV en la barra lateral: fondo oscuro y textos legibles */
section[data-testid="stSidebar"] [data-testid="stExpander"] details {{
    background: transparent; border: 1px solid rgba(232, 241, 242, .35); border-radius: .6rem; }}
section[data-testid="stSidebar"] [data-testid="stExpander"] summary,
section[data-testid="stSidebar"] [data-testid="stExpander"] summary * {{
    background: transparent; color: #E8F1F2; fill: #E8F1F2; }}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {{ background: rgba(232, 241, 242, .08);
    border: 1px dashed rgba(232, 241, 242, .45); }}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] * {{ color: #E8F1F2; }}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button {{ background: #E8F1F2; border: none; }}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button,
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button * {{ color: {PETROLEO}; }}
section[data-testid="stSidebar"] [data-testid="stFileChipName"],
section[data-testid="stSidebar"] [data-testid="stFileChipName"] ~ * {{ color: {PETROLEO}; }}
section[data-testid="stSidebar"] [data-testid="stDownloadButton"] button * {{ color: white; }}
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
.st-key-metodo_correlacion [data-testid="stRadioOption"]:has(input:checked) {{
    background: {RUTA}; border-color: {RUTA}; }}
.st-key-metodo_correlacion [data-testid="stRadioOption"]:has(input:checked) p {{ color: white; font-weight: 600; }}

/* Leyenda del mapa */
.leyenda {{ display: flex; gap: 1.2rem; flex-wrap: wrap; font-size: .85rem; color: #4E6A70; margin: .2rem 0 .8rem; }}
.leyenda span {{ display: inline-flex; align-items: center; gap: .4rem; }}
.leyenda i {{ width: 12px; height: 12px; border-radius: 50%; display: inline-block; }}

/* Resultado del plan */
.plan {{ display: flex; flex-wrap: wrap; gap: 2.4rem; align-items: baseline; border: 1.5px solid {RUTA};
         border-radius: 8px; padding: 1rem 1.4rem; margin: 0 0 1.4rem; background: white; }}
.plan .cifra {{ font-family: 'Archivo', sans-serif; font-weight: 800; font-size: 1.7rem; color: {PETROLEO};
                line-height: 1; }}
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


@st.cache_data(show_spinner=False)
def matriz_carretera_gold() -> pd.DataFrame:
    """Lee la matriz vial de Gold."""
    return leer_matriz_carretera()


def pedidos_activos() -> pd.DataFrame:
    """Pedidos CSV validados o, si no hay, los pedidos reales de Gold."""
    pedidos_csv = st.session_state.get("pedidos_csv_activos")
    if pedidos_csv is None:
        return cargar(TablaGold.PEDIDOS.value)

    pedidos = pedidos_csv.copy()
    pedidos["DistanciaKm"] = haversine_km(
        MATARO_LAT, MATARO_LON, pedidos["Latitud"], pedidos["Longitud"]
    )
    matriz = matriz_carretera_gold()
    destinos = set(pedidos["IdDestino"])
    destinos_matriz = set(matriz.index) & set(matriz.columns)
    if ORIGEN_ETIQUETA in destinos_matriz and destinos <= destinos_matriz:
        pedidos["CarreteraKm"] = pedidos["IdDestino"].map(matriz.loc[ORIGEN_ETIQUETA])
        st.session_state["csv_usa_matriz_carretera"] = True
    else:
        pedidos["CarreteraKm"] = pedidos["DistanciaKm"]
        st.session_state["csv_usa_matriz_carretera"] = False
        st.info(t("csv.linea_recta"))
    return pedidos


@st.cache_data(show_spinner=False)
def csv_ejemplo_500() -> bytes:
    """Genera un CSV de ejemplo desde un escenario de 500 pedidos del generador."""
    with TemporaryDirectory() as carpeta:
        configuracion = GeneradorConfig(n_pedidos=500, n_escenarios=1)
        generar_dataset(carpeta, configuracion)
        tablas = cargar_escenario(carpeta, "train", 1)
        pedidos = build_orders(tablas)
    provincias = tablas["Provincias"].set_index("IdProvincia")["Nombre"]
    pedidos["Provincia"] = pedidos["IdProvincia"].map(provincias).fillna("—")
    columnas = [
        "IdPedido", "IdDestino", "Unidades", "MargenJITDias", "Latitud", "Longitud",
        "FechaListo", "Provincia",
    ]
    return pedidos[columnas].to_csv(index=False).encode("utf-8")


def cota_inferior_camiones(unidades_totales: float, capacidad: float) -> int:
    """Mínimo de viajes por capacidad, sin tener en cuenta distancias ni caducidad."""
    return math.ceil(unidades_totales / capacidad)


@st.cache_data(ttl=3600, show_spinner=False)
def gasoleo_hoy():
    """Precio actual del gasóleo o el último guardado, actualizado cada hora."""
    return precio_gasoleo()


@st.cache_resource(show_spinner=False)
def planes_guardados() -> dict:
    """Planes precalculados para los parámetros del simulador."""
    return leer_planes()


@st.cache_data(show_spinner=False)
def _plan_rutas(
    capacidad: int,
    velocidad: float,
    espera: float,
    pedidos: pd.DataFrame,
    usar_plan_guardado: bool,
    usar_matriz_carretera: bool,
) -> PlanRutas:
    """Usa el plan precalculado si existe; en otro caso optimiza con el coste base."""
    guardado = (
        planes_guardados().get(clave(capacidad, velocidad, COSTE_KM, espera))
        if usar_plan_guardado else None
    )
    if guardado is not None:
        return guardado
    matriz = matriz_carretera_gold() if usar_matriz_carretera else None
    return resolver(pedidos, capacidad, velocidad_kmh=velocidad, coste_km=COSTE_KM,
                    espera_max_horas=espera, matriz_km=matriz)


@st.cache_data(show_spinner=False)
def planificar(
    capacidad: int,
    velocidad: float,
    coste_km: float,
    espera: float,
    pedidos: pd.DataFrame,
    usar_plan_guardado: bool,
    usar_matriz_carretera: bool,
) -> PlanRutas:
    """Plan de rutas con su coste actualizado; las rutas no dependen del coste por km."""
    return con_coste(
        _plan_rutas(capacidad, velocidad, espera, pedidos, usar_plan_guardado, usar_matriz_carretera),
        coste_km,
    )


def _firma_pedidos(pedidos: pd.DataFrame) -> str:
    """Identifica los pedidos activos para invalidar planes de otra carga."""
    huellas = pd.util.hash_pandas_object(pedidos, index=True).values.tobytes()
    return hashlib.sha256(huellas).hexdigest()


def volver_a_pedidos_reales() -> None:
    """Limpia el CSV seleccionado y deja activa la capa Gold."""
    st.session_state["pedidos_csv_subido_version"] = (
        st.session_state.get("pedidos_csv_subido_version", 0) + 1
    )
    st.session_state.pop("pedidos_csv_activos", None)
    st.session_state.pop("csv_usa_matriz_carretera", None)
    st.session_state.pop("plan", None)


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
            for p, h in zip(ruta.paradas, ruta.horas_llegada, strict=False))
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
    """Trazado por carretera de cada viaje, juntando los tramos guardados (y pidiendo a OSRM solo
    los que falten). Así en Render, donde OSRM no responde, las rutas también van por carretera.
    En caché: el mismo plan no se vuelve a montar."""
    tramos = tramos_guardados()
    return [trazado_viaje(e, v, tramos) for e, v in zip(etiquetas, viajes, strict=True)]


def viajes_del_plan(plan: PlanRutas, pedidos: pd.DataFrame) -> tuple[tuple, tuple]:
    """De cada viaje: las etiquetas (Mataró, IdDestino de cada parada, Mataró) y sus (lat, lon)."""
    por_id = pedidos.set_index("IdPedido")
    sede = (MATARO_LAT, MATARO_LON)
    etiquetas = tuple((ORIGEN_ETIQUETA, *(int(por_id.at[p, "IdDestino"]) for p in ruta.paradas), ORIGEN_ETIQUETA)
                      for ruta in plan.rutas)
    viajes = tuple((sede, *((float(por_id.at[p, "Latitud"]), float(por_id.at[p, "Longitud"]))
                            for p in ruta.paradas), sede) for ruta in plan.rutas)
    return etiquetas, viajes


def crear_mapa(pedidos: pd.DataFrame, velocidad: float, plan: PlanRutas | None = None,
               formas: list | None = None) -> folium.Map:
    """Mapa con Mataró, los pedidos por distancia y, si hay plan, la ruta de cada viaje."""
    mapa = folium.Map(location=[40.3, -2.6], zoom_start=6, tiles=None)
    folium.TileLayer("OpenStreetMap", name=t("mapa.capa")).add_to(mapa)
    # Fondo en grises para que destaquen los pedidos
    mapa.get_root().header.add_child(folium.Element(
        "<style>.leaflet-tile-pane{filter:grayscale(1) brightness(1.08) contrast(.85) opacity(.8);}</style>"))
    # Animaciones: los pedidos brotan en oleadas por distancia y Mataró late
    mapa.get_root().header.add_child(folium.Element(css_mapa()))

    # Mataró: un rombo petróleo, distinto de los pedidos, con una onda que late
    folium.Marker(
        [MATARO_LAT, MATARO_LON],
        tooltip=t("mapa.sede"),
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
        for ruta, (forma, rectos) in zip(plan.rutas, formas, strict=True):
            folium.PolyLine(
                forma, color=RUTA, weight=2.5, opacity=0.6,
                dash_array="6 6" if rectos else None,
                tooltip=t("mapa.ruta", camion=ruta.camion, viaje=ruta.viaje, pedidos=len(ruta.paradas),
                          unidades=miles(ruta.unidades), km=f"{ruta.km:.0f}", horas=f"{ruta.horas:.1f}"),
            ).add_to(mapa)

    u_min, u_max = pedidos["Unidades"].min(), pedidos["Unidades"].max()
    clave_pedido = (
        "mapa.pedido_recta"
        if plan is not None and plan.distancias is TipoDistancia.LINEA_RECTA
        else "mapa.pedido"
    )
    for p in pedidos.sort_values("CarreteraKm", ascending=False).itertuples():
        proporcion = 0.5 if u_max == u_min else (p.Unidades - u_min) / (u_max - u_min)
        radio = 5 + 7 * proporcion
        franja = FranjaDistancia.de(p.CarreteraKm)
        folium.CircleMarker(
            [p.Latitud, p.Longitud], radius=radio, color="white", weight=1.5,
            fill=True, fill_color=franja.color, fill_opacity=0.9, className=clase_franja(franja),
            tooltip=folium.Tooltip(t(clave_pedido, id=p.IdPedido, provincia=p.Provincia,
                                     unidades=miles(p.Unidades), km=f"{p.CarreteraKm:.0f}",
                                     horas=f"{p.CarreteraKm / velocidad:.1f}")),
        ).add_to(mapa)
    return mapa


st.markdown(CSS, unsafe_allow_html=True)
st.markdown(css_animaciones(separador_miles()), unsafe_allow_html=True)

# --- Barra lateral: la flota ---------------------------------------------------
with st.sidebar:
    st.radio(t("idioma.etiqueta"), list(IDIOMAS), key=CLAVE_IDIOMA, format_func=IDIOMAS.get,
             horizontal=True, label_visibility="collapsed")
    st.query_params["lang"] = st.session_state[CLAVE_IDIOMA]
    st.markdown(f'<div class="lateral-titulo">{t("lateral.titulo")}</div>'
                f'<div class="lateral-texto">{t("lateral.texto")}</div>', unsafe_allow_html=True)
    capacidad = st.number_input(t("lateral.capacidad"), min_value=1000, max_value=100000,
                                value=20000, step=1000, help=t("lateral.capacidad_ayuda"))
    velocidad = st.number_input(t("lateral.velocidad"), min_value=30, max_value=120, value=80, step=5)
    modo_coste = st.radio(
        t("lateral.modo_coste"),
        ["gasoleo_hoy", "fijo"],
        format_func=lambda modo: t(f"lateral.{modo}"),
        horizontal=True,
        key="modo_coste",
        help=t("lateral.modo_coste_ayuda"),
    )
    if modo_coste == "fijo":
        coste_km = st.number_input(t("lateral.coste"), min_value=0.10, max_value=10.0, value=COSTE_KM,
                                   step=0.05, format="%.2f")
    else:
        consumo = st.number_input(t("lateral.consumo"), min_value=10.0, max_value=60.0,
                                  value=CONSUMO_L_100KM, step=1.0, format="%.0f")
        otros = st.number_input(
            t("lateral.otros_costes"),
            min_value=0.0,
            max_value=5.0,
            value=OTROS_COSTES_KM,
            step=0.05,
            format="%.2f",
            help=t("lateral.otros_costes_ayuda"),
        )
        try:
            with st.spinner(t("gasoleo.consultando")):
                gasoleo = gasoleo_hoy()
        except FileNotFoundError:
            gasoleo = None
        if gasoleo is None:
            st.warning(t("gasoleo.no_guardado"))
            coste_km = COSTE_KM
        else:
            coste_km = round(coste_con_gasoleo(gasoleo.eur_litro, consumo, otros), 2)
            dia = gasoleo.fecha.split(" ")[0]
            origen = (t("gasoleo.hoy", fecha=dia) if gasoleo.en_directo
                      else t("gasoleo.ultimo_guardado", fecha=dia))
            detalle = t(
                "gasoleo.detalle",
                precio=decimal(gasoleo.eur_litro, 3),
                origen=origen,
                gasolineras=miles(gasoleo.gasolineras),
                coste=decimal(coste_km),
            )
            st.markdown(
                f'<div class="lateral-texto gasoleo">{detalle}</div>',
                unsafe_allow_html=True,
            )
    st.write("")
    espera = st.select_slider(
        t("lateral.espera"), options=[0, 12, 24, 48], value=0,
        format_func=lambda h: t("lateral.espera_formato", h=h), help=t("lateral.espera_ayuda"))
    calcular = st.button(t("lateral.calcular"), type="primary", width="stretch")
    with st.expander(t("csv.titulo"), expanded=False):
        version_csv = st.session_state.get("pedidos_csv_subido_version", 0)
        clave_csv = "pedidos_csv_subido" if version_csv == 0 else f"pedidos_csv_subido_{version_csv}"
        archivo_csv = st.file_uploader(t("csv.subir"), type=["csv"], key=clave_csv)
        if archivo_csv is not None:
            try:
                st.session_state["pedidos_csv_activos"] = convertir_csv_pedidos(archivo_csv.getvalue())
            except ValueError as error:
                st.session_state.pop("pedidos_csv_activos", None)
                st.error(str(error))
        st.button(t("csv.volver"), on_click=volver_a_pedidos_reales)
        st.download_button(
            t("csv.ejemplo"),
            data=csv_ejemplo_500(),
            file_name="pedidos_ejemplo_500.csv",
            mime="text/csv",
        )

# --- Cabecera y tira de expedición --------------------------------------------
try:
    pedidos = pedidos_activos()
except FileNotFoundError as error:
    st.error(t("error.datos", error=error))
    st.stop()
csv_activo = st.session_state.get("pedidos_csv_activos") is not None
usar_matriz_carretera = not csv_activo or st.session_state.get("csv_usa_matriz_carretera", False)
unidades = pedidos["Unidades"].sum()
fecha_pedidos = f"{pedidos['FechaPedido'].min():%d/%m/%Y}"
minimo = cota_inferior_camiones(unidades, capacidad)

st.markdown(
    f'<div class="cabecera"><div><h1>{t("cabecera.titulo")}</h1>'
    f'<p>{t("cabecera.subtitulo")}</p></div>'
    f'<div class="sello">{t("cabecera.sello", n=len(pedidos), fecha=fecha_pedidos)}</div></div>',
    unsafe_allow_html=True)

# Entrada animada solo la primera vez; después solo se anima el mínimo si cambia
entrada, clase_cambio = estado_animacion(st.session_state, minimo)
st.markdown(
    f'<div class="{"tira intro" if entrada else "tira"}">'
    f'<div class="parada origen"><div class="punto"></div><div class="valor">{t("tira.origen")}</div>'
    f'<div class="que">{t("tira.origen_que")}</div></div>'
    f'<div class="parada"><div class="punto"></div><div class="valor">{cifra_animada(len(pedidos))}</div>'
    f'<div class="que">{t("tira.pedidos")}</div></div>'
    f'<div class="parada"><div class="punto"></div>'
    f'<div class="valor">{cifra_animada(pedidos["IdDestino"].nunique())}</div>'
    f'<div class="que">{t("tira.destinos")}</div></div>'
    f'<div class="parada"><div class="punto"></div><div class="valor">{cifra_animada(int(unidades))}</div>'
    f'<div class="que">{t("tira.unidades")}</div></div>'
    f'<div class="{f"parada final {clase_cambio}".strip()}"><div class="punto"></div>'
    f'<div class="valor">{cifra_animada(minimo)}</div>'
    f'<div class="que">{t("tira.minimo")}</div>'
    f'<div class="nota">{t("tira.nota", capacidad=miles(capacidad))}</div></div>'
    f'{RECORRIDO_HTML if entrada else ""}'
    '</div>',
    unsafe_allow_html=True)

# --- Plan de rutas ---------------------------------------------------------------
parametros = (int(capacidad), float(velocidad), float(coste_km), float(espera))
firma_pedidos = _firma_pedidos(pedidos)
if calcular:
    with st.spinner(t("plan.calculando")):
        plan_calculado = planificar(
            *parametros, pedidos, not csv_activo, usar_matriz_carretera
        )
        st.session_state["plan"] = (parametros, firma_pedidos, plan_calculado)

plan, plan_actual = None, False
if "plan" in st.session_state:
    parametros_plan, firma_plan, plan = st.session_state["plan"]
    plan_actual = parametros_plan == parametros and firma_plan == firma_pedidos
    sin_servir = len(plan.pedidos_sin_servir)
    estado = (t("plan.ok") if not sin_servir else t("plan.sin_servir", n=sin_servir))
    if not plan_actual:
        estado = t("plan.desactualizado")
    etiqueta_km = (
        t("plan.km_recta") if plan.distancias is TipoDistancia.LINEA_RECTA else t("plan.km")
    )
    st.markdown(
        f'<div class="{"plan" if plan_actual else "plan viejo"}">'
        f'<div><div class="cifra ruta">{plan.num_camiones}</div><div class="que">{t("plan.camiones")}</div></div>'
        f'<div><div class="cifra">{plan.num_viajes}</div><div class="que">{t("plan.viajes")}</div></div>'
        f'<div><div class="cifra">{miles(round(plan.km_totales))}</div><div class="que">{etiqueta_km}</div></div>'
        f'<div><div class="cifra">{miles(round(plan.coste_total))} €</div>'
        f'<div class="que">{t("plan.coste")}</div></div>'
        f'<div><div class="cifra">{len(pedidos) - sin_servir}/{len(pedidos)}</div>'
        f'<div class="que">{t("plan.servidos")}</div></div>'
        f'<div class="estado">{estado}</div></div>',
        unsafe_allow_html=True)

# --- Pestañas ------------------------------------------------------------------
tab_mapa, tab_rutas, tab_pedidos, tab_analisis, tab_calidad, tab_como = st.tabs(
    [t("tabs.mapa"), t("tabs.rutas"), t("tabs.pedidos"), t("tabs.analisis"), t("tabs.calidad"),
     t("tabs.como")])

with tab_mapa:
    leyenda = "".join(
        f'<span><i style="background:{franja.color}"></i>{franja.etiqueta}</span>' for franja in FranjaDistancia)
    formas = None
    nota_rutas = ""
    if plan_actual:
        with st.spinner(t("mapa.dibujando")):
            formas = trazados_viajes(*viajes_del_plan(plan, pedidos))
        sin_trazado = sum(rectos > 0 for _, rectos in formas)
        nota_rutas = (f'<span>{t("mapa.nota_rutas")}</span>' if not sin_trazado else
                      f'<span>{t("mapa.nota_rutas_sin", n=sin_trazado)}</span>')
    st.markdown(f'<div class="leyenda">{leyenda}<span>{t("mapa.tamano")}'
                f'</span>{nota_rutas}</div>', unsafe_allow_html=True)
    st_folium(crear_mapa(pedidos, velocidad, plan if plan_actual else None, formas),
              height=560, use_container_width=True, returned_objects=[])

with tab_rutas:
    if not plan_actual:
        st.markdown(t("rutas.vacio"))
    else:
        rutas = tabla_rutas(plan, pedidos, int(capacidad))
        st.dataframe(
            rutas, hide_index=True, height=560, width="stretch",
            column_config={
                "Camion": st.column_config.NumberColumn(t("rutas.camion"), format="%d"),
                "Viaje": st.column_config.NumberColumn(t("rutas.viaje"), format="%d"),
                "Salida": st.column_config.NumberColumn(
                    t("rutas.sale"), format="+%.0f h", help=t("rutas.sale_ayuda")),
                "Recorrido": st.column_config.TextColumn(t("rutas.recorrido"), width="large"),
                "Pedidos": st.column_config.NumberColumn(t("rutas.pedidos"), format="%d"),
                "Unidades": None,
                "Carga": st.column_config.ProgressColumn(t("rutas.carga"), format="%d %%", min_value=0,
                                                         max_value=100),
                "Km": st.column_config.NumberColumn(t("rutas.km"), format="%d"),
                "Horas": st.column_config.NumberColumn(t("rutas.horas"), format="%.1f h"),
                "Coste": st.column_config.NumberColumn(t("rutas.coste"), format="%d €"),
                "Holgura": st.column_config.NumberColumn(
                    t("rutas.holgura"), format="%.0f h", help=t("rutas.holgura_ayuda")),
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
            "IdPedido": st.column_config.NumberColumn(t("pedidos.pedido"), format="%d"),
            "Provincia": st.column_config.TextColumn(t("graf.provincia")),
            "Unidades": st.column_config.ProgressColumn(
                t("pedidos.unidades"), format="%d", min_value=0, max_value=int(tabla["Unidades"].max())),
            "CarreteraKm": st.column_config.ProgressColumn(
                t("pedidos.km"), format="%.0f", min_value=0,
                max_value=float(tabla["CarreteraKm"].max())),
            "HorasIda": st.column_config.NumberColumn(t("pedidos.horas"), format="%.1f h"),
            "CosteIdaVuelta": st.column_config.NumberColumn(t("pedidos.coste"), format="%.0f €",
                                                            help=t("pedidos.coste_ayuda")),
            "MargenJITDias": st.column_config.NumberColumn(t("pedidos.dias"), format=t("pedidos.dias_formato")),
        },
    )

with tab_analisis:
    pestana_analisis(pedidos, cargar(TablaGold.CORRELACIONES.value))

with tab_calidad:
    pestana_calidad(cargar(TablaGold.CALIDAD.value), cargar(TablaGold.OUTLIERS.value))

with tab_como:
    st.markdown(t("como.texto"), unsafe_allow_html=True)
    st.markdown(f'<div class="caducidad">{t("como.caducidad")}</div>', unsafe_allow_html=True)
