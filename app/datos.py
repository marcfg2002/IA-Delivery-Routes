"""Datos del simulador: lectura de la capa Gold, pedidos activos (BBDD de clase, BBDD grande o CSV),
gasóleo y planes."""
from __future__ import annotations

import hashlib
import math
from tempfile import TemporaryDirectory

import pandas as pd
import streamlit as st
from idiomas import t

from ia_delivery import optimizador
from ia_delivery.bbdd_grande import PEDIDOS_GRANDE, PLANES_GRANDE
from ia_delivery.combustible import precio_gasoleo
from ia_delivery.data import MATARO_LAT, MATARO_LON, build_orders, haversine_km
from ia_delivery.distancias import ORIGEN_ETIQUETA
from ia_delivery.generador import GeneradorConfig, cargar_escenario, generar_dataset
from ia_delivery.gold import TablaGold, leer_gold, leer_matriz_carretera
from ia_delivery.optimizador import COSTE_KM, PlanRutas
from ia_delivery.planes import clave, con_coste, leer_planes, tabla_a_planes

FUENTE_CLASE, FUENTE_GRANDE, FUENTE_CSV = "profes", "grande", "csv"
CLAVE_BBDD = "bbdd"  # la BBDD elegida en la barra lateral


@st.cache_data
def cargar(nombre_tabla: str) -> pd.DataFrame:
    """Lee una tabla Gold ya preparada: pedidos, calidad, outliers o correlaciones."""
    return leer_gold(TablaGold(nombre_tabla))


@st.cache_data(show_spinner=False)
def matriz_carretera_gold() -> pd.DataFrame:
    """Lee la matriz vial de Gold."""
    return leer_matriz_carretera()


@st.cache_data(show_spinner=False)
def pedidos_grande() -> pd.DataFrame:
    """Los 5.000 pedidos de la BBDD grande (`python -m ia_delivery.bbdd_grande`)."""
    return pd.read_parquet(PEDIDOS_GRANDE)


def fuente_pedidos() -> str:
    """De dónde salen los pedidos: el CSV subido si hay uno; si no, la BBDD elegida."""
    if st.session_state.get("pedidos_csv_activos") is not None:
        return FUENTE_CSV
    return st.session_state.get(CLAVE_BBDD, FUENTE_CLASE)


def pedidos_activos() -> pd.DataFrame:
    """Pedidos CSV validados o, si no hay, los de la BBDD elegida (la de clase o la grande)."""
    pedidos_csv = st.session_state.get("pedidos_csv_activos")
    if pedidos_csv is None:
        if fuente_pedidos() == FUENTE_GRANDE:
            return pedidos_grande()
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
def planes_guardados(fuente: str = FUENTE_CLASE) -> dict:
    """Planes precalculados para los parámetros del simulador, de la BBDD de clase o de la grande."""
    if fuente == FUENTE_GRANDE:
        return tabla_a_planes(pd.read_parquet(PLANES_GRANDE)) if PLANES_GRANDE.exists() else {}
    return leer_planes()


@st.cache_data(show_spinner=False)
def _plan_rutas(
    capacidad: int,
    velocidad: float,
    espera: float,
    pedidos: pd.DataFrame,
    usar_plan_guardado: bool,
    usar_matriz_carretera: bool,
    fuente: str = FUENTE_CLASE,
) -> PlanRutas:
    """Usa el plan precalculado si existe; en otro caso optimiza con el coste base."""
    guardado = (
        planes_guardados(fuente).get(clave(capacidad, velocidad, COSTE_KM, espera))
        if usar_plan_guardado else None
    )
    if guardado is not None:
        return guardado
    matriz = matriz_carretera_gold() if usar_matriz_carretera else None
    return optimizador.resolver(pedidos, capacidad, velocidad_kmh=velocidad, coste_km=COSTE_KM,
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
    fuente: str = FUENTE_CLASE,
) -> PlanRutas:
    """Plan de rutas con su coste actualizado; las rutas no dependen del coste por km."""
    return con_coste(
        _plan_rutas(capacidad, velocidad, espera, pedidos, usar_plan_guardado, usar_matriz_carretera, fuente),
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
