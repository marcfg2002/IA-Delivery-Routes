"""
Mapa 3D del reparto con pydeck, el motor de mapas 3D que trae Streamlit (issue #11).

De Mataró salen arcos hacia cada destino, del color de su franja de distancia y más gruesos
cuanto más carga lleva el pedido. En cada destino se levanta una columna según sus unidades.
Cuando esté el optimizador, los arcos serán las rutas de cada camión.
"""
from __future__ import annotations

from enum import Enum

import pandas as pd
import pydeck as pdk

from formato import decimal, miles
from ia_delivery.data import MATARO_LAT, MATARO_LON
from paleta import PETROLEO, FranjaDistancia

ALTURA_POR_UNIDAD_M = 12        # una columna de 8.000 unidades mide 96 km
RADIO_COLUMNA_M = 6_000
GROSOR_MIN_PX, GROSOR_MAX_PX = 1.0, 4.0
ALFA_ARCO = 170                 # algo transparentes: 133 arcos salen del mismo punto y se cruzan
ALTURA_ARCO = 0.3               # más bajos que el valor por defecto (1) para no tapar las columnas
RADIO_SEDE_M = 16_000
ALTURA_ETIQUETA_M = 45_000
BLANCO = [255, 255, 255, 255]
VISTA_INICIAL = pdk.ViewState(latitude=39.2, longitude=-3.0, zoom=5.4, pitch=48, bearing=-10)
TOOLTIP = {
    "html": "<b>{Titulo}</b><br/>{Detalle}",
    "style": {"backgroundColor": PETROLEO, "color": "white", "fontFamily": "'Public Sans', sans-serif",
              "fontSize": "13px", "borderRadius": "6px", "padding": "8px 10px"},
}


class VistaMapa(Enum):
    """Vistas de la pestaña Mapa; la primera es la que se abre."""

    TRES_D = "Rutas en 3D"
    DOS_D = "Mapa 2D"

    @property
    def etiqueta(self) -> str:
        return self.value


def hex_a_rgb(color: str, alfa: int = 255) -> list[int]:
    """'#0E7C86' -> [14, 124, 134, 255], el formato de color de pydeck."""
    limpio = color.lstrip("#")
    return [int(limpio[i:i + 2], 16) for i in (0, 2, 4)] + [alfa]


def _color_franja(km: float, alfa: int = 255) -> list[int]:
    return hex_a_rgb(FranjaDistancia.de(km).color, alfa)


def datos_arcos(pedidos: pd.DataFrame, velocidad: float) -> pd.DataFrame:
    """Un arco por pedido, de Mataró a su destino, con color, grosor y texto del tooltip."""
    unidades, km = pedidos["Unidades"], pedidos["DistanciaKm"]
    rango = max(unidades.max() - unidades.min(), 1)
    horas = km / velocidad
    return pd.DataFrame({
        "IdPedido": pedidos["IdPedido"], "Unidades": unidades, "DistanciaKm": km,
        "OrigenLon": MATARO_LON, "OrigenLat": MATARO_LAT,
        "Longitud": pedidos["Longitud"], "Latitud": pedidos["Latitud"],
        "Color": [_color_franja(d, ALFA_ARCO) for d in km],
        "Grosor": GROSOR_MIN_PX + (GROSOR_MAX_PX - GROSOR_MIN_PX) * (unidades - unidades.min()) / rango,
        "Titulo": [f"Pedido {i} · {p}" for i, p in zip(pedidos["IdPedido"], pedidos["Provincia"])],
        "Detalle": [f"{miles(u)} unidades · {miles(d)} km · {decimal(h, 1)} h de ida"
                    for u, d, h in zip(unidades, km, horas)],
    })


def datos_columnas(pedidos: pd.DataFrame) -> pd.DataFrame:
    """Una columna por destino; su altura son las unidades de todos sus pedidos."""
    destinos = pedidos.groupby("IdDestino", as_index=False).agg(
        Longitud=("Longitud", "first"), Latitud=("Latitud", "first"), Provincia=("Provincia", "first"),
        DistanciaKm=("DistanciaKm", "first"), Unidades=("Unidades", "sum"), Pedidos=("IdPedido", "count"))
    return destinos.assign(
        Altura=destinos["Unidades"] * ALTURA_POR_UNIDAD_M,
        Color=[_color_franja(d) for d in destinos["DistanciaKm"]],
        Titulo=[f"Destino en {p}" for p in destinos["Provincia"]],
        Detalle=[f"{miles(u)} unidades en {n} pedido{'s' if n > 1 else ''} · {miles(d)} km de Mataró"
                 for u, n, d in zip(destinos["Unidades"], destinos["Pedidos"], destinos["DistanciaKm"])],
    )


def _capa_sede() -> list[pdk.Layer]:
    sede = pd.DataFrame({"Longitud": [MATARO_LON], "Latitud": [MATARO_LAT], "Titulo": ["Mataró"],
                         "Detalle": ["Sede de IA DELIVERY SL: de aquí salen todos los camiones"],
                         "Elevacion": [ALTURA_ETIQUETA_M]})
    punto = pdk.Layer("ScatterplotLayer", data=sede, get_position=["Longitud", "Latitud"],
                      get_radius=RADIO_SEDE_M, get_fill_color=hex_a_rgb(PETROLEO), stroked=True,
                      get_line_color=BLANCO, line_width_min_pixels=2, pickable=True)
    # El nombre flota en el aire para que no lo tapen los arcos que salen de Mataró
    nombre = pdk.Layer("TextLayer", data=sede, get_position=["Longitud", "Latitud", "Elevacion"], get_text="Titulo",
                       get_size=15, get_color=hex_a_rgb(PETROLEO), get_pixel_offset=[0, -24],
                       font_weight=700, character_set=pdk.types.String("auto"),  # para la «ó» de Mataró
                       font_family=pdk.types.String("'Public Sans', Helvetica, Arial, sans-serif"), background=True, get_background_color=[255, 255, 255, 230],
                       background_padding=[6, 3])
    return [punto, nombre]


def mapa_3d(pedidos: pd.DataFrame, velocidad: float) -> pdk.Deck:
    """Vista 3D inclinada: columnas por destino, arcos desde Mataró y la sede."""
    columnas = pdk.Layer(
        "ColumnLayer", data=datos_columnas(pedidos), get_position=["Longitud", "Latitud"],
        get_elevation="Altura", radius=RADIO_COLUMNA_M, get_fill_color="Color", extruded=True,
        pickable=True, auto_highlight=True, highlight_color=hex_a_rgb(PETROLEO, 160))
    arcos = pdk.Layer(
        "ArcLayer", data=datos_arcos(pedidos, velocidad), get_source_position=["OrigenLon", "OrigenLat"],
        get_target_position=["Longitud", "Latitud"], get_source_color=hex_a_rgb(PETROLEO, ALFA_ARCO),
        # Texto literal: pydeck convierte los textos sueltos en expresiones ("@@=pixels")
        get_target_color="Color", get_width="Grosor", width_units=pdk.types.String("pixels"),
        get_height=ALTURA_ARCO,
        pickable=True, auto_highlight=True, highlight_color=hex_a_rgb(PETROLEO))
    return pdk.Deck(layers=[columnas, arcos, *_capa_sede()], initial_view_state=VISTA_INICIAL,
                    map_provider="carto", map_style="light", tooltip=TOOLTIP)
