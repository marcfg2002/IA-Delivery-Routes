"""Pruebas del ejemplo mínimo de OR-Tools: 1 camión, Mataró y 5 destinos inventados."""
from itertools import permutations

import pytest

from ia_delivery.ejemplo_ortools import (
    DEPOSITO,
    DESTINOS_INVENTADOS,
    METROS_POR_KM,
    describir_ruta,
    matriz_distancias_m,
    resolver_ruta,
)


def _mejor_distancia_fuerza_bruta_m(matriz):
    """Prueba todos los órdenes posibles (5! = 120) y devuelve la distancia más corta."""
    destinos = range(1, len(matriz))
    return min(
        sum(matriz[a][b] for a, b in zip((0, *orden), (*orden, 0), strict=False))
        for orden in permutations(destinos)
    )


@pytest.fixture(scope="module")
def caso():
    puntos = (DEPOSITO, *DESTINOS_INVENTADOS)
    matriz = matriz_distancias_m(puntos)
    return puntos, matriz, resolver_ruta(matriz)


def test_un_deposito_y_cinco_destinos(caso):
    puntos, _, _ = caso
    assert len(puntos) == 6
    assert puntos[0][0].startswith("Mataró")


def test_matriz_simetrica_con_diagonal_cero(caso):
    _, matriz, _ = caso
    n = len(matriz)
    assert all(matriz[i][i] == 0 for i in range(n))
    assert all(matriz[i][j] == matriz[j][i] for i in range(n) for j in range(n))


def test_distancia_mataro_barcelona_razonable(caso):
    puntos, matriz, _ = caso
    barcelona = next(i for i, p in enumerate(puntos) if "Barcelona" in p[0])
    assert 25 < matriz[0][barcelona] / METROS_POR_KM < 35  # unos 28 km en línea recta


def test_ruta_sale_y_vuelve_a_mataro(caso):
    _, _, ruta = caso
    assert ruta.paradas[0] == 0
    assert ruta.paradas[-1] == 0


def test_ruta_visita_cada_destino_una_sola_vez(caso):
    _, _, ruta = caso
    assert sorted(ruta.paradas[1:-1]) == [1, 2, 3, 4, 5]


def test_distancia_total_es_la_suma_de_los_tramos(caso):
    _, matriz, ruta = caso
    tramos_m = sum(matriz[a][b] for a, b in zip(ruta.paradas, ruta.paradas[1:], strict=False))
    assert ruta.distancia_km == pytest.approx(tramos_m / METROS_POR_KM)


def test_ruta_es_la_optima(caso):
    _, matriz, ruta = caso
    optima_km = _mejor_distancia_fuerza_bruta_m(matriz) / METROS_POR_KM
    assert ruta.distancia_km == pytest.approx(optima_km)


def test_describir_ruta_lista_tramos_y_total(caso):
    puntos, matriz, ruta = caso
    texto = describir_ruta(ruta, puntos, matriz)
    assert texto.count(" -> ") == 6  # 5 destinos + vuelta a Mataró
    assert f"Total: {ruta.distancia_km:.1f} km" in texto
