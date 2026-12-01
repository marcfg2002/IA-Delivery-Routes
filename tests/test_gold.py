"""Pruebas de la capa Gold: las tablas que lee el simulador, ya preparadas."""
import pandas as pd
import pytest

from ia_delivery.data import build_orders, load_tables
from ia_delivery.gold import (
    COMANDO_GOLD,
    GOLD_DIR,
    TablaGold,
    construir_gold,
    guardar_gold,
    leer_gold,
)


@pytest.fixture(scope="module")
def tablas():
    return load_tables()


@pytest.fixture(scope="module")
def gold(tablas):
    return construir_gold(tablas)


def test_construye_las_tres_tablas(gold):
    assert set(gold) == set(TablaGold)


def test_pedidos_una_fila_por_pedido_con_provincia(gold):
    pedidos = gold[TablaGold.PEDIDOS]
    assert len(pedidos) == 133
    assert pedidos["IdPedido"].is_unique
    assert pedidos["Provincia"].notna().all()


def test_pedidos_mismos_valores_que_build_orders(gold, tablas):
    esperado = build_orders(tablas)
    pedidos = gold[TablaGold.PEDIDOS]
    pd.testing.assert_series_equal(pedidos["Unidades"], esperado["Unidades"])
    pd.testing.assert_series_equal(pedidos["DistanciaKm"], esperado["DistanciaKm"])


def test_calidad_una_fila_por_tabla_de_la_bbdd(gold, tablas):
    assert set(gold[TablaGold.CALIDAD]["Tabla"]) == set(tablas)


def test_outliers_por_columna_de_las_tablas_de_la_bbdd(gold, tablas):
    outliers = gold[TablaGold.OUTLIERS]
    assert set(outliers["Tabla"]) <= set(tablas)
    assert {"Cantidad", "CaducidadDias"} <= set(outliers["Columna"])


def test_correlaciones_entre_menos_uno_y_uno(gold):
    valores = gold[TablaGold.CORRELACIONES]["Valor"]
    assert valores.between(-1, 1).all()


def test_guardar_y_leer_ida_y_vuelta(gold, tmp_path):
    rutas = guardar_gold(gold, tmp_path)
    assert {r.name for r in rutas} == {t.archivo for t in TablaGold}
    for tabla, df in gold.items():
        pd.testing.assert_frame_equal(leer_gold(tabla, tmp_path), df)


def test_leer_sin_generar_explica_como_hacerlo(tmp_path):
    with pytest.raises(FileNotFoundError, match=COMANDO_GOLD):
        leer_gold(TablaGold.PEDIDOS, tmp_path)


@pytest.mark.parametrize("tabla", list(TablaGold))
def test_gold_del_repositorio_al_dia(gold, tabla):
    # El simulador lee data/gold: si cambian los datos o el código, hay que regenerarla
    pd.testing.assert_frame_equal(leer_gold(tabla, GOLD_DIR), gold[tabla])


def test_pedidos_traen_los_km_por_carretera(gold):
    pedidos = gold[TablaGold.PEDIDOS]
    assert pedidos["CarreteraKm"].notna().all()
    assert (pedidos["CarreteraKm"] >= 0.98 * pedidos["DistanciaKm"]).all()


def test_matriz_carretera_ida_y_vuelta_por_parquet(gold, tmp_path):
    from ia_delivery.carreteras import cargar_matriz_carretera
    from ia_delivery.gold import leer_matriz_carretera

    guardar_gold(gold, tmp_path)
    pd.testing.assert_frame_equal(leer_matriz_carretera(tmp_path), cargar_matriz_carretera()[0],
                                  check_names=False)
