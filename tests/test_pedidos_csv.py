"""Pruebas de conversión y validación de pedidos en CSV."""
import pandas as pd
import pytest

from ia_delivery.pedidos_csv import convertir_csv_pedidos


def _csv(datos):
    return pd.DataFrame(datos).to_csv(index=False).encode("utf-8")


def test_convierte_columnas_minimas_y_usa_caducidad_minima():
    pedidos = convertir_csv_pedidos(
        _csv({
            "IdPedido": [1],
            "IdDestino": [12],
            "Unidades": [0],
            "CaducidadMinDias": [7],
            "Latitud": [41.5],
            "Longitud": [2.4],
        })
    )

    assert pedidos.loc[0, "MargenJITDias"] == 7
    assert pedidos.loc[0, "Provincia"] == "—"
    assert pedidos["FechaListo"].nunique() == 1


def test_rechaza_columnas_necesarias_ausentes():
    with pytest.raises(ValueError, match="Faltan columnas necesarias.*MargenJITDias"):
        convertir_csv_pedidos(_csv({"IdPedido": [1], "Unidades": [10]}))


def test_reutiliza_validacion_de_ids_repetidos():
    with pytest.raises(ValueError, match="IdPedido repetidos"):
        convertir_csv_pedidos(
            _csv({
                "IdPedido": [1, 1],
                "IdDestino": [12, 12],
                "Unidades": [10, 20],
                "MargenJITDias": [7, 7],
                "Latitud": [41.5, 41.5],
                "Longitud": [2.4, 2.4],
            })
        )


@pytest.mark.parametrize(
    ("columna", "valor", "mensaje"),
    [
        ("Unidades", -1, "unidades.*negativas"),
        ("MargenJITDias", -1, "margen.*negativos"),
        ("Latitud", 45, "coordenadas"),
        ("IdPedido", 1.5, "números enteros"),
        ("Longitud", None, "Longitud.*vacíos"),
    ],
)
def test_rechaza_valores_invalidos(columna, valor, mensaje):
    datos = {
        "IdPedido": [1],
        "IdDestino": [12],
        "Unidades": [10],
        "MargenJITDias": [7],
        "Latitud": [41.5],
        "Longitud": [2.4],
    }
    datos[columna] = [valor]

    with pytest.raises(ValueError, match=mensaje):
        convertir_csv_pedidos(_csv(datos))
