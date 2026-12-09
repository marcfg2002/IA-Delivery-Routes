"""Cabecera del simulador y resumen del plan de rutas."""
from __future__ import annotations

import pandas as pd
import streamlit as st
from animaciones import RECORRIDO_HTML, cifra_animada, estado_animacion
from datos import (
    FUENTE_CLASE,
    FUENTE_CSV,
    FUENTE_GRANDE,
    _firma_pedidos,
    cota_inferior_camiones,
    fuente_pedidos,
    planificar,
)
from formato import miles
from idiomas import t

from ia_delivery.optimizador import PlanRutas, TipoDistancia


def cabecera(pedidos: pd.DataFrame, capacidad: int) -> None:
    """Título, sello con los pedidos y la tira de expedición con el mínimo de camiones."""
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


def plan_de_rutas(flota, pedidos: pd.DataFrame) -> tuple[PlanRutas | None, bool]:
    """Calcula el plan al pulsar el botón y enseña su resumen. Devuelve el plan y si está al día."""
    fuente = fuente_pedidos()
    csv_activo = fuente == FUENTE_CSV
    # La BBDD grande no tiene km por carretera para sus 1.500 destinos: va en línea recta
    usar_matriz_carretera = fuente == FUENTE_CLASE or (
        csv_activo and st.session_state.get("csv_usa_matriz_carretera", False))
    capacidad, velocidad, coste_km, espera, calcular = (
        flota.capacidad, flota.velocidad, flota.coste_km, flota.espera, flota.calcular)
    parametros = (int(capacidad), float(velocidad), float(coste_km), float(espera))
    firma_pedidos = _firma_pedidos(pedidos)
    if calcular:
        with st.spinner(t("bbdd.lenta") if fuente == FUENTE_GRANDE else t("plan.calculando")):
            plan_calculado = planificar(
                *parametros, pedidos, not csv_activo, usar_matriz_carretera, fuente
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
    return plan, plan_actual
