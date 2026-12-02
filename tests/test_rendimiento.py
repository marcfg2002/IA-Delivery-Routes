"""Pruebas del análisis de rendimiento del optimizador (Goal 6)."""
import pandas as pd

from ia_delivery.gold import TablaGold, leer_gold, leer_matriz_carretera
from ia_delivery.rendimiento import COLUMNAS, analizar, escenario, graficos


def test_el_mismo_escenario_sale_siempre_igual():
    pedidos = leer_gold(TablaGold.PEDIDOS)

    pd.testing.assert_frame_equal(escenario(pedidos, 50), escenario(pedidos, 50))


def test_un_escenario_puede_tener_mas_pedidos_que_los_reales():
    pedidos = leer_gold(TablaGold.PEDIDOS)

    grande = escenario(pedidos, 300)

    assert len(grande) == 300
    assert list(grande["IdPedido"]) == list(range(1, 301))  # cada pedido con su propio IdPedido


def test_con_tantos_pedidos_como_los_reales_son_los_reales():
    pedidos = leer_gold(TablaGold.PEDIDOS)

    assert sorted(escenario(pedidos, len(pedidos))["Unidades"]) == sorted(pedidos["Unidades"])


def test_analizar_da_una_fila_por_caso():
    pedidos = leer_gold(TablaGold.PEDIDOS)

    resultados = analizar(pedidos, tamanos=(5, 8), tiempos_s=(1,), matriz_km=leer_matriz_carretera())

    assert list(resultados.columns) == list(COLUMNAS)
    assert list(resultados["Pedidos"]) == [5, 8]
    assert (resultados["Camiones"] >= resultados["MinimoCapacidad"]).all()
    assert (resultados["SinServir"] == 0).all()
    assert resultados["CumpleRNF1"].all()


def test_graficos_escribe_los_png(tmp_path):
    resultados = pd.DataFrame(
        [[50, 1, 2.0, 16, 15, 20_000, 0, True], [500, 1, 9.0, 160, 150, 200_000, 0, True]],
        columns=COLUMNAS,
    )

    rutas = graficos(resultados, tmp_path)

    assert len(rutas) == 2
    assert all(ruta.exists() and ruta.stat().st_size > 0 for ruta in rutas)
