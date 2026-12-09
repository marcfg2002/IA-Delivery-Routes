"""Barra lateral del simulador: idioma, base de datos, flota, coste, espera y pedidos en CSV."""
from __future__ import annotations

from dataclasses import dataclass

import streamlit as st
from datos import CLAVE_BBDD, FUENTE_CLASE, FUENTE_GRANDE, csv_ejemplo_500, gasoleo_hoy, volver_a_pedidos_reales
from formato import decimal, miles
from idiomas import CLAVE_IDIOMA, IDIOMAS, t

from ia_delivery.combustible import CONSUMO_L_100KM, OTROS_COSTES_KM
from ia_delivery.combustible import coste_km as coste_con_gasoleo
from ia_delivery.optimizador import COSTE_KM
from ia_delivery.pedidos_csv import convertir_csv_pedidos


@dataclass(frozen=True)
class Flota:
    """Lo que el usuario elige en la barra lateral."""
    capacidad: int
    velocidad: float
    coste_km: float
    espera: float
    calcular: bool


def barra_lateral() -> Flota:
    """Barra lateral: idioma, base de datos, flota, coste por km, espera máxima, botón de calcular y CSV propio."""
    with st.sidebar:
        st.radio(t("idioma.etiqueta"), list(IDIOMAS), key=CLAVE_IDIOMA, format_func=IDIOMAS.get,
                 horizontal=True, label_visibility="collapsed")
        st.query_params["lang"] = st.session_state[CLAVE_IDIOMA]
        st.markdown(f'<div class="lateral-titulo">{t("lateral.titulo")}</div>'
                    f'<div class="lateral-texto">{t("lateral.texto")}</div>', unsafe_allow_html=True)
        st.radio(t("bbdd.etiqueta"), [FUENTE_CLASE, FUENTE_GRANDE], key=CLAVE_BBDD,
                 format_func=lambda fuente: t(f"bbdd.{fuente}"), horizontal=True, help=t("bbdd.ayuda"))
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
    return Flota(int(capacidad), float(velocidad), float(coste_km), float(espera), calcular)
