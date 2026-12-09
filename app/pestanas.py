"""
Pestañas «Análisis» y «Calidad de datos» del simulador.

Solo leen tablas Gold ya preparadas y las dibujan: no hacen ingeniería de datos.
Los textos están en tres idiomas (ver idiomas.py).
"""
from __future__ import annotations

import pandas as pd
import streamlit as st
from formato import decimal, miles
from graficos import (
    boxplot_distancia,
    dispersion_distancia_unidades,
    etiquetas,
    histograma_unidades,
    mapa_calor_correlacion,
)
from idiomas import existe, idioma, t

from ia_delivery.analisis import MetodoCorrelacion, matriz_correlacion, relacion_mas_fuerte

CLAVE_METODO = "metodo_correlacion"
# Lectura orientativa de un coeficiente, de más fuerte a más débil (clave del texto en idiomas.py)
UMBRALES_INTENSIDAD = ((0.7, "int.fuerte"), (0.4, "int.moderada"), (0.2, "int.debil"))
# Por qué van juntas las variables que más se relacionan en estos datos (clave del texto en idiomas.py)
EXPLICACIONES = {
    frozenset({"DistanciaKm", "Longitud"}): "analisis.expl_distancia_longitud",
    frozenset({"Unidades", "Importe"}): "analisis.expl_unidades_importe",
}


def intensidad(valor: float) -> str:
    """Describe un coeficiente con palabras: «fuerte e inversa», «débil y directa»… (según el idioma)."""
    clave = next((clave for umbral, clave in UMBRALES_INTENSIDAD if abs(valor) >= umbral), None)
    if clave is None:
        return t("int.nula")
    sentido = "directa" if valor > 0 else "inversa"
    return f"{t(clave)} {t(f'int.y_{sentido}')} {t(f'int.{sentido}')}"


def etiqueta_metodo(metodo: MetodoCorrelacion) -> str:
    """Nombre del coeficiente. En español sale del código original; en otros idiomas, de idiomas.py."""
    clave = f"metodo.{metodo.name.lower()}.etiqueta"
    return t(clave) if idioma() != "es" and existe(clave) else metodo.etiqueta


def descripcion_metodo(metodo: MetodoCorrelacion) -> str:
    """Explicación del coeficiente. En español sale del código original; en otros idiomas, de idiomas.py."""
    clave = f"metodo.{metodo.name.lower()}.descripcion"
    return t(clave) if idioma() != "es" and existe(clave) else metodo.descripcion


def _recuadro(html: str) -> None:
    """Muestra un recuadro de texto con el estilo de la pestaña."""
    st.markdown(f'<div class="recuadro">{html}</div>', unsafe_allow_html=True)


def _distribuciones(pedidos: pd.DataFrame) -> None:
    """Histograma de unidades y reparto por distancia, uno al lado del otro."""
    izquierda, derecha = st.columns(2, gap="large")
    with izquierda:
        st.markdown(f"##### {t('analisis.p_unidades')}")
        st.altair_chart(histograma_unidades(pedidos), width="stretch")
        st.caption(t("analisis.c_histograma", min=miles(pedidos["Unidades"].min()),
                     max=miles(pedidos["Unidades"].max())))
    with derecha:
        st.markdown(f"##### {t('analisis.p_lejos')}")
        st.altair_chart(boxplot_distancia(pedidos), width="stretch")
        st.caption(t("analisis.c_boxplot"))


def _relaciones(pedidos: pd.DataFrame, correl: pd.DataFrame) -> MetodoCorrelacion:
    """Dispersión distancia-unidades y matriz de correlación; devuelve el método elegido."""
    izquierda, derecha = st.columns(2, gap="large")
    with izquierda:
        st.markdown(f"##### {t('analisis.p_grandes')}")
        st.altair_chart(dispersion_distancia_unidades(pedidos), width="stretch")
        r = matriz_correlacion(correl, MetodoCorrelacion.PEARSON).loc["DistanciaKm", "Unidades"]
        st.caption(t("analisis.c_dispersion", r=decimal(r), intensidad=intensidad(r)))
    with derecha:
        st.markdown(f"##### {t('analisis.p_juntas')}")
        metodo = st.radio(t("analisis.coeficiente"), list(MetodoCorrelacion), key=CLAVE_METODO,
                          format_func=etiqueta_metodo, horizontal=True)
        st.altair_chart(mapa_calor_correlacion(matriz_correlacion(correl, metodo)), width="stretch")
        st.caption(t("analisis.c_mapa_calor", metodo=etiqueta_metodo(metodo),
                     descripcion=descripcion_metodo(metodo)))
    return metodo


def pestana_analisis(pedidos: pd.DataFrame, correl: pd.DataFrame) -> None:
    """Análisis exploratorio (EDA) de los pedidos: distribuciones, outliers y correlaciones."""
    st.markdown(f'<div class="como">{t("analisis.intro")}</div>', unsafe_allow_html=True)
    _distribuciones(pedidos)
    metodo = _relaciones(pedidos, correl)
    a, b, valor = relacion_mas_fuerte(correl, metodo)
    clave = EXPLICACIONES.get(frozenset({a, b}))
    nombres = etiquetas()
    _recuadro(t("analisis.recuadro", metodo=etiqueta_metodo(metodo), a=nombres.get(a, a), b=nombres.get(b, b),
                valor=decimal(valor), intensidad=intensidad(valor), explicacion=t(clave) if clave else ""))


def _columna_pct(titulo: str) -> st.column_config.ProgressColumn:
    """Columna de tabla con barra de progreso para un porcentaje de 0 a 100."""
    return st.column_config.ProgressColumn(titulo, format="%.1f %%", min_value=0, max_value=100, width="small")


def _tabla_resumen(calidad: pd.DataFrame) -> None:
    """Tabla con filas, nulos y duplicados de cada tabla de la base de datos."""
    st.dataframe(
        calidad, hide_index=True, width="stretch",
        column_config={
            "Tabla": st.column_config.TextColumn(t("calidad.tabla")),
            "Filas": st.column_config.NumberColumn(t("calidad.filas"), format="localized"),
            "PctNulos": _columna_pct(t("calidad.pct_nulos")),
            "PctDuplicados": _columna_pct(t("calidad.pct_duplicados")),
            "PctOutliers": _columna_pct(t("calidad.pct_outliers")),
            "Medidas": st.column_config.TextColumn(t("calidad.medidas"), width="large",
                                                   help=t("calidad.medidas_ayuda")),
        },
    )


def _tabla_outliers(outliers: pd.DataFrame) -> None:
    """Tabla de outliers por columna, de más a menos porcentaje."""
    st.dataframe(
        outliers.sort_values("PctOutliers", ascending=False), hide_index=True, width="stretch",
        column_config={
            "Tabla": st.column_config.TextColumn(t("calidad.tabla")),
            "Columna": st.column_config.TextColumn(t("calidad.columna"), width="medium"),
            "Min": st.column_config.NumberColumn(t("calidad.min"), format="%.1f"),
            "Max": st.column_config.NumberColumn(t("calidad.max"), format="%.1f"),
            "LimiteInferior": st.column_config.NumberColumn(t("calidad.limite_inf"), format="%.1f"),
            "LimiteSuperior": st.column_config.NumberColumn(t("calidad.limite_sup"), format="%.1f"),
            "PctOutliers": _columna_pct(t("calidad.pct_outliers")),
        },
    )


def pestana_calidad(calidad: pd.DataFrame, outliers: pd.DataFrame) -> None:
    """Informe de calidad de las tablas de la base de datos: nulos, duplicados y outliers."""
    st.markdown(f'<div class="como">{t("calidad.intro")}</div>', unsafe_allow_html=True)
    filas = int(calidad["Filas"].sum())
    nulos, duplicados = calidad["PctNulos"].max(), calidad["PctDuplicados"].max()
    estado = t("calidad.estado_ok") if nulos == 0 and duplicados == 0 else t("calidad.estado_incidencias")
    st.markdown(f"##### {t('calidad.titulo', tablas=len(calidad), filas=miles(filas), estado=estado)}")
    _tabla_resumen(calidad)

    st.markdown(f"##### {t('calidad.atipicos')}")
    _tabla_outliers(outliers)
    peor = outliers.loc[outliers["PctOutliers"].idxmax()]
    _recuadro(t("calidad.recuadro", columna=peor["Columna"], tabla=peor["Tabla"],
                pct=decimal(peor["PctOutliers"], 1), limite=decimal(peor["LimiteSuperior"], 1),
                maximo=decimal(peor["Max"], 1)))
