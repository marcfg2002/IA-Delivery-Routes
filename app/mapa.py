"""Mapa de los pedidos y de las rutas de cada viaje por carretera."""
from __future__ import annotations

import folium
import pandas as pd
import streamlit as st
from animaciones import clase_franja, css_mapa
from datos import cargar
from formato import miles
from idiomas import t
from paleta import PETROLEO, RUTA, FranjaDistancia

from ia_delivery.data import MATARO_LAT, MATARO_LON
from ia_delivery.distancias import ORIGEN_ETIQUETA
from ia_delivery.gold import TablaGold
from ia_delivery.optimizador import PlanRutas, TipoDistancia
from ia_delivery.trazados import indice_tramos, trazado_viaje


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
