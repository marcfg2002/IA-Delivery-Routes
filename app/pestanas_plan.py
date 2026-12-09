"""Pestañas del plan: mapa, rutas, pedidos y «Cómo funciona»."""
from __future__ import annotations

import pandas as pd
import streamlit as st
from datos import FUENTE_GRANDE, fuente_pedidos
from idiomas import t
from mapa import crear_mapa, trazados_viajes, viajes_del_plan
from paleta import FranjaDistancia
from streamlit_folium import st_folium

from ia_delivery.optimizador import HORAS_CONDUCCION_DIA, PlanRutas
from ia_delivery.viajes import HORAS_POR_DIA, horas_reales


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



def pestana_mapa(plan, plan_actual: bool, pedidos: pd.DataFrame, velocidad: float) -> None:
    """Mapa con los pedidos y, si el plan está al día, las rutas por carretera."""
    leyenda = "".join(
        f'<span><i style="background:{franja.color}"></i>{franja.etiqueta}</span>' for franja in FranjaDistancia)
    formas = None
    nota_rutas = ""
    if plan_actual:
        if fuente_pedidos() == FUENTE_GRANDE:
            # La BBDD grande va en línea recta: no hay tramos guardados y pedir miles a OSRM no acaba
            formas = [(list(v), len(v) - 1) for v in viajes_del_plan(plan, pedidos)[1]]
        else:
            with st.spinner(t("mapa.dibujando")):
                formas = trazados_viajes(*viajes_del_plan(plan, pedidos))
        sin_trazado = sum(rectos > 0 for _, rectos in formas)
        nota_rutas = (f'<span>{t("mapa.nota_rutas_recta")}</span>' if fuente_pedidos() == FUENTE_GRANDE else
                      f'<span>{t("mapa.nota_rutas")}</span>' if not sin_trazado else
                      f'<span>{t("mapa.nota_rutas_sin", n=sin_trazado)}</span>')
    st.markdown(f'<div class="leyenda">{leyenda}<span>{t("mapa.tamano")}'
                f'</span>{nota_rutas}</div>', unsafe_allow_html=True)
    st_folium(crear_mapa(pedidos, velocidad, plan if plan_actual else None, formas),
              height=560, use_container_width=True, returned_objects=[])


def pestana_rutas(plan, plan_actual: bool, pedidos: pd.DataFrame, capacidad: int) -> None:
    """Tabla con lo que hace cada camión en cada viaje."""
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



def pestana_pedidos(pedidos: pd.DataFrame, velocidad: float, coste_km: float) -> None:
    """Tabla de pedidos con km, horas y coste si fueran solos en un camión."""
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


def pestana_como() -> None:
    """Explicación corta del simulador para el usuario."""
    st.markdown(t("como.texto"), unsafe_allow_html=True)
    st.markdown(f'<div class="caducidad">{t("como.caducidad")}</div>', unsafe_allow_html=True)
