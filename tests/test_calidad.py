"""Pruebas unitarias de las métricas de calidad de datos (% nulos, % duplicados, % outliers)."""
import math

import pandas as pd
import pytest

from ia_delivery.calidad import columnas_medida, detalle_outliers, pct_outliers_iqr, resumen_calidad


def test_columnas_medida_descarta_ids_codigos_y_texto():
    df = pd.DataFrame({
        "IdPedido": [1, 2], "CodigoPostal": [8301, 8302], "Nombre": ["a", "b"],
        "Cantidad": [10, 20], "Precio": [1.5, 2.5],
    })
    assert columnas_medida(df) == ["Cantidad", "Precio"]


def test_outliers_iqr_detecta_el_valor_extremo():
    # Q1 = 2, Q3 = 4, IQR = 2 -> límites [-1, 7]: solo el 100 queda fuera (1 de 5)
    assert pct_outliers_iqr(pd.Series([1, 2, 3, 4, 100])) == pytest.approx(20.0)


def test_outliers_iqr_sin_extremos_es_cero():
    assert pct_outliers_iqr(pd.Series([10, 11, 12, 13, 14])) == 0.0


def test_outliers_iqr_ignora_nulos_y_serie_vacia():
    assert pct_outliers_iqr(pd.Series([1, 2, 3, 4, 100, None])) == pytest.approx(20.0)
    assert pct_outliers_iqr(pd.Series([], dtype=float)) == 0.0


@pytest.fixture
def tablas():
    return {
        "Ventas": pd.DataFrame({
            "IdVenta": [1, 2, 3, 3],
            "Importe": [10.0, None, 12.0, 12.0],
        }),
        "Ciudades": pd.DataFrame({"IdCiudad": [1, 2], "Nombre": ["Mataró", "Vic"]}),
    }


def test_resumen_una_fila_por_tabla(tablas):
    resumen = resumen_calidad(tablas)
    assert list(resumen["Tabla"]) == ["Ventas", "Ciudades"]
    assert list(resumen["Filas"]) == [4, 2]
    assert list(resumen["Columnas"]) == [2, 2]


def test_resumen_calcula_nulos_y_duplicados(tablas):
    ventas = resumen_calidad(tablas).set_index("Tabla").loc["Ventas"]
    assert ventas["PctNulos"] == pytest.approx(100 * 1 / 8)  # 1 celda vacía de 8
    assert ventas["PctDuplicados"] == pytest.approx(25.0)    # la última fila repite la tercera
    assert ventas["Medidas"] == "Importe"


def test_resumen_tabla_sin_medidas(tablas):
    ciudades = resumen_calidad(tablas).set_index("Tabla").loc["Ciudades"]
    assert ciudades["PctOutliers"] == 0.0
    assert ciudades["Medidas"] == ""


def test_resumen_no_modifica_las_tablas(tablas):
    antes = {n: df.copy() for n, df in tablas.items()}
    resumen_calidad(tablas)
    for nombre, df in tablas.items():
        pd.testing.assert_frame_equal(df, antes[nombre])


def test_detalle_outliers_una_fila_por_columna_de_medida():
    tablas = {"Lineas": pd.DataFrame({"IdLinea": range(5), "Cantidad": [1, 2, 3, 4, 100]})}
    detalle = detalle_outliers(tablas)
    assert list(detalle.columns) == [
        "Tabla", "Columna", "Min", "Max", "LimiteInferior", "LimiteSuperior", "PctOutliers"]
    fila = detalle.iloc[0]
    assert (fila["Tabla"], fila["Columna"]) == ("Lineas", "Cantidad")
    assert (fila["Min"], fila["Max"]) == (1, 100)
    assert (fila["LimiteInferior"], fila["LimiteSuperior"]) == (-1.0, 7.0)
    assert fila["PctOutliers"] == pytest.approx(20.0)


def test_detalle_outliers_sin_medidas_queda_vacio(tablas):
    detalle = detalle_outliers({"Ciudades": tablas["Ciudades"]})
    assert detalle.empty
    assert "PctOutliers" in detalle.columns


def test_porcentajes_entre_0_y_100(tablas):
    resumen = resumen_calidad(tablas)
    for col in ["PctNulos", "PctDuplicados", "PctOutliers"]:
        assert all(0 <= v <= 100 and not math.isnan(v) for v in resumen[col])
