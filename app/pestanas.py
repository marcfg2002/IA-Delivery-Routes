"""
Pestañas «Análisis» y «Calidad de datos» del simulador.

Solo leen tablas Gold ya preparadas y las dibujan: no hacen ingeniería de datos.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from graficos import (
    ETIQUETAS,
    boxplot_distancia,
    dispersion_distancia_unidades,
    histograma_unidades,
    mapa_calor_correlacion,
)
from ia_delivery.analisis import MetodoCorrelacion, matriz_correlacion, relacion_mas_fuerte

CLAVE_METODO = "metodo_correlacion"
# Lectura orientativa de un coeficiente, de más fuerte a más débil
UMBRALES_INTENSIDAD = ((0.7, "fuerte"), (0.4, "moderada"), (0.2, "débil"))
# Por qué van juntas las variables que más se relacionan en estos datos
EXPLICACIONES = {
    frozenset({"DistanciaKm", "Longitud"}): "Mataró está en el extremo este de la península: cuanto más al oeste "
    "está un destino (longitud menor), más lejos queda. Es geografía, no una causa del negocio.",
    frozenset({"Unidades", "Importe"}): "Cuantas más unidades lleva un pedido, más cuesta: el importe sale de "
    "multiplicar unidades por precio.",
}


def _decimal(valor: float, decimales: int = 2) -> str:
    return f"{valor:.{decimales}f}".replace(".", ",")


def _miles(valor: float) -> str:
    return f"{valor:,.0f}".replace(",", ".")


def intensidad(valor: float) -> str:
    """Describe un coeficiente con palabras: «fuerte e inversa», «débil y directa»…"""
    fuerza = next((texto for umbral, texto in UMBRALES_INTENSIDAD if abs(valor) >= umbral), None)
    if fuerza is None:
        return "prácticamente nula"
    sentido = "directa" if valor > 0 else "inversa"
    return f"{fuerza} {'e' if sentido.startswith('i') else 'y'} {sentido}"


def _recuadro(html: str) -> None:
    st.markdown(f'<div class="recuadro">{html}</div>', unsafe_allow_html=True)


def _distribuciones(pedidos: pd.DataFrame) -> None:
    izquierda, derecha = st.columns(2, gap="large")
    with izquierda:
        st.markdown("##### ¿Cuántas unidades lleva cada pedido?")
        st.altair_chart(histograma_unidades(pedidos), width="stretch")
        st.caption(f"**Histograma**: distribución de una variable numérica. Los pedidos llevan entre "
                   f"{_miles(pedidos['Unidades'].min())} y {_miles(pedidos['Unidades'].max())} unidades, "
                   "así que la capacidad del camión decide cuántos caben en un viaje.")
    with derecha:
        st.markdown("##### ¿Hay destinos anormalmente lejos?")
        st.altair_chart(boxplot_distancia(pedidos), width="stretch")
        st.caption("**Boxplot**: mediana, cuartiles y outliers (lo que queda a más de 1,5 veces el rango "
                   "intercuartílico de la caja). Cada punto es un pedido.")


def _relaciones(pedidos: pd.DataFrame, correl: pd.DataFrame) -> MetodoCorrelacion:
    izquierda, derecha = st.columns(2, gap="large")
    with izquierda:
        st.markdown("##### ¿Los pedidos lejanos son más grandes?")
        st.altair_chart(dispersion_distancia_unidades(pedidos), width="stretch")
        r = matriz_correlacion(correl, MetodoCorrelacion.PEARSON).loc["DistanciaKm", "Unidades"]
        st.caption(f"**Gráfico de dispersión**: relación entre dos variables. Pearson = {_decimal(r)}: "
                   f"relación {intensidad(r)}. El tamaño del pedido no depende de lo lejos que esté.")
    with derecha:
        st.markdown("##### ¿Qué variables van juntas?")
        metodo = st.radio("Coeficiente de correlación", list(MetodoCorrelacion), key=CLAVE_METODO,
                          format_func=lambda m: m.etiqueta, horizontal=True)
        st.altair_chart(mapa_calor_correlacion(matriz_correlacion(correl, metodo)), width="stretch")
        st.caption(f"**Mapa de calor** de la matriz de correlación (de −1 a 1). {metodo.etiqueta}: "
                   f"{metodo.descripcion}")
    return metodo


def pestana_analisis(pedidos: pd.DataFrame, correl: pd.DataFrame) -> None:
    """Análisis exploratorio (EDA) de los pedidos: distribuciones, outliers y correlaciones."""
    st.markdown('<div class="como">Estudio de los pedidos antes de optimizar las rutas. Cada gráfico responde '
                'a una pregunta con el tipo de gráfico que mejor la contesta.</div>', unsafe_allow_html=True)
    _distribuciones(pedidos)
    metodo = _relaciones(pedidos, correl)
    a, b, valor = relacion_mas_fuerte(correl, metodo)
    explicacion = EXPLICACIONES.get(frozenset({a, b}), "")
    _recuadro(f"<b>Correlación no implica causalidad.</b> Con {metodo.etiqueta}, la relación más fuerte es "
              f"<b>{ETIQUETAS.get(a, a)} ↔ {ETIQUETAS.get(b, b)}</b> ({_decimal(valor)}, {intensidad(valor)}). "
              f"{explicacion}")


def _columna_pct(titulo: str) -> st.column_config.ProgressColumn:
    return st.column_config.ProgressColumn(titulo, format="%.1f %%", min_value=0, max_value=100, width="small")


def _tabla_resumen(calidad: pd.DataFrame) -> None:
    st.dataframe(
        calidad, hide_index=True, width="stretch",
        column_config={
            "Filas": st.column_config.NumberColumn("Filas", format="localized"),
            "PctNulos": _columna_pct("% nulos"),
            "PctDuplicados": _columna_pct("% duplicados"),
            "PctOutliers": _columna_pct("% outliers"),
            "Medidas": st.column_config.TextColumn("Columnas analizadas", width="large", help="Columnas "
                                                   "numéricas que son magnitudes; los identificadores y códigos "
                                                   "no se miran."),
        },
    )


def _tabla_outliers(outliers: pd.DataFrame) -> None:
    st.dataframe(
        outliers.sort_values("PctOutliers", ascending=False), hide_index=True, width="stretch",
        column_config={
            "Columna": st.column_config.TextColumn("Columna", width="medium"),
            "Min": st.column_config.NumberColumn("Mínimo", format="%.1f"),
            "Max": st.column_config.NumberColumn("Máximo", format="%.1f"),
            "LimiteInferior": st.column_config.NumberColumn("Límite inferior", format="%.1f"),
            "LimiteSuperior": st.column_config.NumberColumn("Límite superior", format="%.1f"),
            "PctOutliers": _columna_pct("% outliers"),
        },
    )


def pestana_calidad(calidad: pd.DataFrame, outliers: pd.DataFrame) -> None:
    """Informe de calidad de las tablas de la base de datos: nulos, duplicados y outliers."""
    st.markdown('<div class="como">Antes de calcular rutas comprobamos que los datos son fiables: valores '
                'vacíos, filas repetidas y valores atípicos en cada tabla de la base de datos.</div>',
                unsafe_allow_html=True)
    filas = int(calidad["Filas"].sum())
    nulos, duplicados = calidad["PctNulos"].max(), calidad["PctDuplicados"].max()
    estado = "sin valores vacíos ni filas repetidas" if nulos == 0 and duplicados == 0 else "con incidencias"
    st.markdown(f"##### {len(calidad)} tablas y {_miles(filas)} filas revisadas, {estado}")
    _tabla_resumen(calidad)

    st.markdown("##### Valores atípicos por columna")
    _tabla_outliers(outliers)
    peor = outliers.loc[outliers["PctOutliers"].idxmax()]
    _recuadro(f"<b>Un outlier no es un error.</b> Con el rango intercuartílico (IQR), un valor es atípico si "
              f"queda fuera de [Q1 − 1,5·IQR, Q3 + 1,5·IQR]. Donde más hay es en <b>{peor['Columna']}</b> de "
              f"{peor['Tabla']}: un {_decimal(peor['PctOutliers'], 1)} % supera "
              f"{_decimal(peor['LimiteSuperior'], 1)} (el máximo es {_decimal(peor['Max'], 1)}). Son valores "
              "reales del negocio, como productos que duran uno o dos años o líneas de pedido grandes, así que "
              "no se borran ni se imputan.")
