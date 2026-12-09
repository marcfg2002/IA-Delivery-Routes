import numpy as np
import pandas as pd
import pytest

from ia_delivery.data import MATARO_LAT, MATARO_LON, haversine_km
from ia_delivery.distancias import ORIGEN_ETIQUETA, matriz_distancias


@pytest.fixture
def pedidos():
    # Dos pedidos al mismo destino (1) para comprobar que se deduplica
    return pd.DataFrame(
        {
            "IdPedido": [10, 11, 12],
            "IdDestino": [1, 1, 2],
            "Latitud": [41.3874, 41.3874, 41.9794],   # Barcelona, Barcelona, Girona
            "Longitud": [2.1686, 2.1686, 2.8214],
        }
    )


def test_forma_y_etiquetas(pedidos):
    m = matriz_distancias(pedidos)
    assert m.shape == (3, 3)  # Mataró + 2 destinos únicos
    assert list(m.index) == [ORIGEN_ETIQUETA, 1, 2]
    assert list(m.columns) == list(m.index)


def test_diagonal_cero_y_simetrica(pedidos):
    m = matriz_distancias(pedidos)
    assert np.allclose(np.diag(m), 0.0)
    assert np.allclose(m.to_numpy(), m.to_numpy().T)


def test_coincide_con_haversine(pedidos):
    m = matriz_distancias(pedidos)
    esperado = haversine_km(MATARO_LAT, MATARO_LON, 41.9794, 2.8214)
    assert m.loc[ORIGEN_ETIQUETA, 2] == pytest.approx(esperado)


def test_mataro_barcelona_aprox(pedidos):
    m = matriz_distancias(pedidos)
    assert m.loc[ORIGEN_ETIQUETA, 1] == pytest.approx(28, abs=3)  # ~28 km en línea recta


def test_destinos_sin_coordenadas_lanza_error(pedidos):
    pedidos.loc[0, "Latitud"] = np.nan
    pedidos.loc[1, "Latitud"] = np.nan  # ambas filas del destino 1
    with pytest.raises(ValueError):
        matriz_distancias(pedidos)
