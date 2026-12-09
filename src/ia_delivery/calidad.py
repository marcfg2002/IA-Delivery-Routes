"""
Métricas de calidad de datos de cada tabla (clase «Advanced Data Cleaning»):
% de valores nulos, % de filas duplicadas y % de outliers.

Los outliers se detectan con el rango intercuartílico (IQR): un valor es atípico
si queda fuera de [Q1 - 1,5·IQR, Q3 + 1,5·IQR]. Solo se mira en las columnas que
son medidas (cantidades, precios, coordenadas…), no en identificadores ni códigos.
"""
from __future__ import annotations

import pandas as pd

FACTOR_IQR = 1.5
PREFIJO_ID = "Id"
# Numéricas pero no son medidas: códigos que no tiene sentido promediar
COLUMNAS_NO_MEDIDA = frozenset({"CodigoPostal", "Telefono", "NumeroLinea"})


def columnas_medida(df: pd.DataFrame) -> list[str]:
    """Columnas numéricas que representan una magnitud (sin Ids ni códigos)."""
    return [
        col for col in df.select_dtypes("number").columns
        if not col.startswith(PREFIJO_ID) and col not in COLUMNAS_NO_MEDIDA
    ]


def _limites_iqr(serie: pd.Series) -> tuple[float, float]:
    """Límites inferior y superior de un valor normal según el rango intercuartílico."""
    q1, q3 = serie.quantile(0.25), serie.quantile(0.75)
    margen = FACTOR_IQR * (q3 - q1)
    return q1 - margen, q3 + margen


def pct_outliers_iqr(serie: pd.Series) -> float:
    """Porcentaje de valores fuera del rango intercuartílico ampliado (nulos excluidos)."""
    valores = serie.dropna()
    if valores.empty:
        return 0.0
    bajo, alto = _limites_iqr(valores)
    return float(100 * (~valores.between(bajo, alto)).mean())


def _pct_outliers_tabla(df: pd.DataFrame, medidas: list[str]) -> float:
    """% de celdas atípicas sobre todas las celdas de medida no nulas de la tabla."""
    celdas = sum(int(df[c].notna().sum()) for c in medidas)
    if celdas == 0:
        return 0.0
    atipicas = sum(pct_outliers_iqr(df[c]) / 100 * df[c].notna().sum() for c in medidas)
    return float(100 * atipicas / celdas)


def _fila_calidad(nombre: str, df: pd.DataFrame) -> dict:
    """Fila del resumen de calidad de una tabla: filas, nulos y duplicados."""
    medidas = columnas_medida(df)
    celdas = df.size
    return {
        "Tabla": nombre,
        "Filas": len(df),
        "Columnas": df.shape[1],
        "PctNulos": float(100 * df.isna().sum().sum() / celdas) if celdas else 0.0,
        "PctDuplicados": float(100 * df.duplicated().mean()) if len(df) else 0.0,
        "PctOutliers": _pct_outliers_tabla(df, medidas),
        "Medidas": ", ".join(medidas),
    }


def resumen_calidad(tablas: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Una fila por tabla con sus métricas de calidad. No modifica las tablas."""
    return pd.DataFrame([_fila_calidad(nombre, df) for nombre, df in tablas.items()])


COLUMNAS_DETALLE = ["Tabla", "Columna", "Min", "Max", "LimiteInferior", "LimiteSuperior", "PctOutliers"]


def detalle_outliers(tablas: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Una fila por columna de medida: rango real, límites IQR y % de valores atípicos."""
    filas = []
    for nombre, df in tablas.items():
        for col in columnas_medida(df):
            valores = df[col].dropna()
            bajo, alto = _limites_iqr(valores)
            filas.append({
                "Tabla": nombre, "Columna": col,
                "Min": float(valores.min()), "Max": float(valores.max()),
                "LimiteInferior": float(bajo), "LimiteSuperior": float(alto),
                "PctOutliers": pct_outliers_iqr(valores),
            })
    return pd.DataFrame(filas, columns=COLUMNAS_DETALLE)
