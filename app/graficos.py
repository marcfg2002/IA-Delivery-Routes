"""
Gráficos del análisis de los pedidos, con Altair (el motor de gráficos que trae Streamlit).

Cada gráfico es el que se recomienda en clase para su pregunta:
histograma (distribución), boxplot (outliers), dispersión (relación entre dos
variables) y mapa de calor (matriz de correlación).
"""
from __future__ import annotations

import altair as alt
import pandas as pd

from paleta import (
    CORRELACION_NEGATIVA,
    CORRELACION_NEUTRA,
    CORRELACION_POSITIVA,
    FUENTE,
    LINEA,
    PETROLEO,
    RUTA,
    TEXTO_SUAVE,
    FranjaDistancia,
)

ETIQUETAS = {
    "Unidades": "Unidades", "Importe": "Importe (€)", "DistanciaKm": "Distancia (km)",
    "Latitud": "Latitud", "Longitud": "Longitud",
}
ALTO = 260
MAX_BARRAS_HISTOGRAMA = 20
UMBRAL_TEXTO_CLARO = 0.55  # a partir de aquí la celda es oscura y el número va en blanco


def _con_estilo(grafico):
    return (
        grafico.configure_axis(
            labelFont=FUENTE, titleFont=FUENTE, labelColor=TEXTO_SUAVE, titleColor=PETROLEO,
            titleFontWeight=600, gridColor=LINEA, domainColor=LINEA, tickColor=LINEA)
        .configure_legend(labelFont=FUENTE, titleFont=FUENTE, labelColor=TEXTO_SUAVE, titleColor=PETROLEO)
        .configure_view(stroke=None)
    )


def _decimal_es(valor: float) -> str:
    return f"{valor:.2f}".replace(".", ",")


def _foco(nearest: bool = False):
    """Selección de la marca que está bajo el ratón (para resaltarla)."""
    return alt.selection_point(on="pointerover", clear="pointerout", empty=False, nearest=nearest)


def histograma_unidades(pedidos: pd.DataFrame):
    """Cuántos pedidos hay de cada tamaño. La barra bajo el ratón se oscurece."""
    foco = _foco()
    grafico = alt.Chart(pedidos).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        x=alt.X("Unidades:Q", bin=alt.Bin(maxbins=MAX_BARRAS_HISTOGRAMA), title="Unidades por pedido",
                axis=alt.Axis(format="d")),
        y=alt.Y("count():Q", title="Pedidos"),
        color=alt.condition(foco, alt.value(PETROLEO), alt.value(RUTA)),
        tooltip=[alt.Tooltip("Unidades:Q", bin=alt.Bin(maxbins=MAX_BARRAS_HISTOGRAMA), title="Unidades"),
                 alt.Tooltip("count():Q", title="Pedidos")],
    ).add_params(foco)
    return _con_estilo(grafico.properties(height=ALTO))


def boxplot_distancia(pedidos: pd.DataFrame):
    """Mediana, cuartiles y outliers de la distancia, con cada pedido como un punto."""
    base = alt.Chart(pedidos)
    caja = base.mark_boxplot(extent=1.5, size=46, color=RUTA, opacity=0.35,
                             median={"color": PETROLEO, "strokeWidth": 3}, outliers={"color": PETROLEO}).encode(
        x=alt.X("DistanciaKm:Q", title="Distancia a Mataró (km)", axis=alt.Axis(format="d")))
    foco = _foco(nearest=True)
    puntos = base.mark_circle(color=PETROLEO).encode(
        x="DistanciaKm:Q",
        yOffset=alt.YOffset("desplazamiento:Q", scale=alt.Scale(domain=[-1, 1])),
        size=alt.condition(foco, alt.value(130), alt.value(34)),
        opacity=alt.condition(foco, alt.value(1.0), alt.value(0.55)),
        tooltip=[alt.Tooltip("IdPedido:Q", title="Pedido"), "Provincia:N",
                 alt.Tooltip("DistanciaKm:Q", title="Distancia (km)", format=".0f")],
    ).transform_calculate(desplazamiento="random() * 1.4 - 0.7").add_params(foco)
    return _con_estilo((caja + puntos).properties(height=ALTO))


def dispersion_distancia_unidades(pedidos: pd.DataFrame):
    """Relación entre lo lejos que está un pedido y lo grande que es."""
    franjas = list(FranjaDistancia)
    datos = pedidos.assign(Franja=pedidos["DistanciaKm"].map(lambda km: FranjaDistancia.de(km).etiqueta))
    foco = _foco(nearest=True)
    grafico = alt.Chart(datos).mark_circle(opacity=0.9, strokeWidth=1.5).encode(
        x=alt.X("DistanciaKm:Q", title="Distancia a Mataró (km)", axis=alt.Axis(format="d")),
        y=alt.Y("Unidades:Q", title="Unidades del pedido", scale=alt.Scale(zero=False), axis=alt.Axis(format="d")),
        # Mismos colores que el mapa; sin leyenda porque la distancia ya está en el eje X
        color=alt.Color("Franja:N", title=None,
                        scale=alt.Scale(domain=[f.etiqueta for f in franjas], range=[f.color for f in franjas]),
                        legend=None),
        size=alt.condition(foco, alt.value(180), alt.value(70)),
        stroke=alt.condition(foco, alt.value(PETROLEO), alt.value("white")),
        tooltip=[alt.Tooltip("IdPedido:Q", title="Pedido"), "Provincia:N", alt.Tooltip("Unidades:Q", format="d"),
                 alt.Tooltip("DistanciaKm:Q", title="Distancia (km)", format=".0f")],
    ).add_params(foco)
    return _con_estilo(grafico.properties(height=ALTO))


def mapa_calor_correlacion(matriz: pd.DataFrame):
    """Matriz de correlación con el valor escrito en cada celda."""
    orden = [ETIQUETAS.get(v, v) for v in matriz.index]
    largo = (
        matriz.rename(index=ETIQUETAS, columns=ETIQUETAS)
        .rename_axis(index="Fila", columns="Columna")
        .stack().rename("Valor").reset_index()
    )
    largo = largo.assign(Texto=largo["Valor"].map(_decimal_es))
    base = alt.Chart(largo).encode(
        x=alt.X("Columna:N", sort=orden, title=None,
                axis=alt.Axis(labelAngle=-40, labelOverlap=False, domain=False, ticks=False)),
        y=alt.Y("Fila:N", sort=orden, title=None, axis=alt.Axis(domain=False, ticks=False)),
    )
    foco = _foco()
    celdas = base.mark_rect(cornerRadius=3).encode(
        color=alt.Color("Valor:Q", title="Correlación",
                        scale=alt.Scale(domain=[-1, 0, 1],
                                        range=[CORRELACION_NEGATIVA, CORRELACION_NEUTRA, CORRELACION_POSITIVA])),
        stroke=alt.condition(foco, alt.value(PETROLEO), alt.value("white")),
        strokeWidth=alt.condition(foco, alt.value(3), alt.value(2)),
        tooltip=["Fila:N", "Columna:N", alt.Tooltip("Texto:N", title="Correlación")],
    ).add_params(foco)
    texto = base.mark_text(font=FUENTE, fontSize=12, fontWeight=600).encode(
        text="Texto:N",
        color=alt.condition(f"abs(datum.Valor) > {UMBRAL_TEXTO_CLARO}", alt.value("white"), alt.value(PETROLEO)),
    )
    return _con_estilo((celdas + texto).properties(height=ALTO + 40))
