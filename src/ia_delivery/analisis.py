"""
Correlaciones entre las variables de los pedidos (clase «Data Visualization & Correlation»).

Se calculan los tres coeficientes vistos en clase y se guardan en formato largo
(una fila por método y par de variables) para que el simulador solo tenga que leerlos.
Recordatorio: correlación no implica causalidad.
"""
from __future__ import annotations

from enum import Enum

import pandas as pd

# Variables de los pedidos que cambian de un pedido a otro (NumLineas y el margen de caducidad son constantes)
VARIABLES_CORRELACION = ("Unidades", "Importe", "DistanciaKm", "Latitud", "Longitud")


class MetodoCorrelacion(Enum):
    """Coeficientes de correlación: clave de pandas, nombre y cuándo usarlo."""

    PEARSON = ("pearson", "Pearson", "Relación lineal entre variables continuas. Sensible a outliers.")
    SPEARMAN = ("spearman", "Spearman",
                "Relación monótona (no tiene por qué ser lineal), basada en rangos. Robusto a outliers.")
    KENDALL = ("kendall", "Kendall", "Basado en pares concordantes. Simple, robusto y útil con pocos datos.")

    def __init__(self, clave: str, etiqueta: str, descripcion: str):
        """Guarda la clave de pandas, el nombre y la explicación del método."""
        self.clave = clave
        self.etiqueta = etiqueta
        self.descripcion = descripcion

    @classmethod
    def desde_clave(cls, clave: str) -> MetodoCorrelacion:
        """Método a partir de su clave de pandas («pearson», «spearman» o «kendall»)."""
        for metodo in cls:
            if metodo.clave == clave:
                return metodo
        raise ValueError(f"Método de correlación desconocido: {clave!r}")


def correlaciones(df: pd.DataFrame, variables=VARIABLES_CORRELACION) -> pd.DataFrame:
    """Matrices de correlación de los tres métodos en formato largo: Metodo, Variable1, Variable2, Valor."""
    datos = df[list(variables)]
    partes = []
    for metodo in MetodoCorrelacion:
        largo = (
            datos.corr(method=metodo.clave)
            .rename_axis(index="Variable1", columns="Variable2")
            .stack()
            .rename("Valor")
            .reset_index()
        )
        partes.append(largo.assign(Metodo=metodo.clave))
    return pd.concat(partes, ignore_index=True)[["Metodo", "Variable1", "Variable2", "Valor"]]


def relacion_mas_fuerte(largo: pd.DataFrame, metodo: MetodoCorrelacion) -> tuple[str, str, float]:
    """Par de variables distintas con la correlación más fuerte (en valor absoluto, con su signo)."""
    filas = largo[(largo["Metodo"] == metodo.clave) & (largo["Variable1"] != largo["Variable2"])]
    mejor = filas.loc[filas["Valor"].abs().idxmax()]
    return mejor["Variable1"], mejor["Variable2"], float(mejor["Valor"])


def matriz_correlacion(largo: pd.DataFrame, metodo: MetodoCorrelacion) -> pd.DataFrame:
    """Vuelve a la matriz cuadrada de un método, con las variables en su orden original."""
    filas = largo[largo["Metodo"] == metodo.clave]
    orden = list(dict.fromkeys(filas["Variable1"]))
    return filas.pivot(index="Variable1", columns="Variable2", values="Valor").loc[orden, orden]
