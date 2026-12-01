"""Comprueba las matrices por carretera guardadas en data/processed (sin llamar a OSRM)."""

import numpy as np
import pytest

from ia_delivery.carreteras import cargar_matriz_carretera, puntos
from ia_delivery.data import build_orders, load_tables
from ia_delivery.distancias import ORIGEN_ETIQUETA, matriz_distancias


@pytest.fixture(scope="module")
def matrices():
    return cargar_matriz_carretera()


@pytest.fixture(scope="module")
def pedidos():
    return build_orders(load_tables())


def test_forma_y_etiquetas(matrices, pedidos):
    km, minutos = matrices
    esperado = puntos(pedidos)["IdDestino"].tolist()
    assert km.shape == minutos.shape == (len(esperado), len(esperado))
    assert km.index.tolist() == esperado == km.columns.tolist()
    assert km.index[0] == ORIGEN_ETIQUETA
    # Todos los destinos de los pedidos están en la matriz
    assert set(pedidos["IdDestino"]) <= set(km.index)


def test_sin_huecos_y_diagonal_cero(matrices):
    for m in matrices:
        assert not m.isna().any().any()
        assert (np.diag(m.values) == 0).all()
        fuera = m.values[~np.eye(len(m), dtype=bool)]
        assert (fuera > 0).all()


def test_carretera_nunca_mas_corta_que_linea_recta(matrices, pedidos):
    km, _ = matrices
    recta = matriz_distancias(pedidos).loc[km.index, km.columns]
    fuera = ~np.eye(len(km), dtype=bool)
    # Margen del 2 % porque OSRM engancha cada punto a la carretera más cercana
    assert (km.values[fuera] >= 0.98 * recta.values[fuera]).all()


def test_velocidades_razonables(matrices):
    km, minutos = matrices
    fuera = ~np.eye(len(km), dtype=bool)
    vel = km.values[fuera] / (minutos.values[fuera] / 60)
    assert 60 < np.median(vel) < 110
