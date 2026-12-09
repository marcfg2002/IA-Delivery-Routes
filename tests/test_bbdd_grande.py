"""Pruebas de la BBDD grande (5.000 pedidos) y de sus planes guardados."""
import hashlib

import numpy as np
import pandas as pd
import pytest

from ia_delivery.bbdd_grande import (
    LINEAS_POR_PEDIDO,
    NUM_DESTINOS,
    NUM_PEDIDOS,
    PEDIDOS_GRANDE,
    PLANES_GRANDE,
    SQL_GRANDE,
    cantidades,
    generar_sql,
    pedidos_y_lineas,
)
from ia_delivery.data import ROOT
from ia_delivery.optimizador import CAPACIDAD_POR_DEFECTO, COSTE_KM, VELOCIDAD_KMH, TipoDistancia
from ia_delivery.planes import ESPERAS_H, clave, tabla_a_planes
from ia_delivery.sql_loader import DEFAULT_SQL, parse_sql_dump

BBDD_PROFES = ROOT / DEFAULT_SQL


def _sha(ruta):
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def test_cantidades_con_las_probabilidades_del_script_de_los_profes():
    valores = cantidades(np.random.default_rng(1), 200_000)

    assert valores.min() >= 1 and valores.max() <= 500
    assert (valores <= 25).mean() == pytest.approx(0.60 + 0.40 * 0.90 * 1 / 100, abs=0.01)
    assert (valores >= 125).mean() == pytest.approx(0.40 * 0.10, abs=0.005)


def test_pedidos_y_lineas_dentro_de_los_rangos_y_reproducibles():
    pedidos, lineas = pedidos_y_lineas(num_pedidos=20, lineas=5, semilla=7)
    otra_vez, _ = pedidos_y_lineas(num_pedidos=20, lineas=5, semilla=7)

    assert len(pedidos) == 20 and len(lineas) == 100
    assert pedidos["IdDestino"].between(1, NUM_DESTINOS).all()
    assert lineas.groupby("IdPedido")["NumeroLinea"].apply(list).map(lambda n: n == [1, 2, 3, 4, 5]).all()
    assert lineas["IdProducto"].between(1, 1000).all()
    pd.testing.assert_frame_equal(pedidos, otra_vez)


def test_la_bbdd_grande_se_lee_con_el_mismo_loader_y_no_toca_la_de_los_profes(tmp_path):
    antes = _sha(BBDD_PROFES)

    ruta = generar_sql(tmp_path / "pequena.sql.gz", num_pedidos=30, lineas=4)
    tablas = parse_sql_dump(ruta)
    profes = parse_sql_dump(BBDD_PROFES)

    assert _sha(BBDD_PROFES) == antes
    assert len(tablas["Pedidos"]) == 30 and len(tablas["LineasPedido"]) == 120
    for catalogo in ("Clientes", "Provincias", "Destinos", "Productos"):
        pd.testing.assert_frame_equal(tablas[catalogo], profes[catalogo])


def test_la_bbdd_grande_del_repositorio_tiene_5000_pedidos():
    pedidos = pd.read_parquet(PEDIDOS_GRANDE)

    assert SQL_GRANDE.exists()
    assert len(pedidos) == NUM_PEDIDOS
    assert (pedidos["NumLineas"] == LINEAS_POR_PEDIDO).all()
    assert pedidos["Unidades"].le(CAPACIDAD_POR_DEFECTO).all()


@pytest.fixture(scope="module")
def planes_grandes():
    return tabla_a_planes(pd.read_parquet(PLANES_GRANDE))


@pytest.mark.parametrize("espera", ESPERAS_H)
def test_los_planes_de_la_bbdd_grande_sirven_todo_sin_pasarse(planes_grandes, espera):
    pedidos = pd.read_parquet(PEDIDOS_GRANDE).set_index("IdPedido")
    plan = planes_grandes[clave(CAPACIDAD_POR_DEFECTO, VELOCIDAD_KMH, COSTE_KM, espera)]
    servidos = [p for ruta in plan.rutas for p in ruta.paradas]

    assert plan.pedidos_sin_servir == ()
    assert sorted(servidos) == sorted(pedidos.index)  # cada pedido una sola vez
    assert all(ruta.unidades <= CAPACIDAD_POR_DEFECTO for ruta in plan.rutas)
    assert plan.distancias is TipoDistancia.LINEA_RECTA
    limite_h = pedidos["MargenJITDias"] * 9  # horas de volante hasta la caducidad
    assert all(h <= limite_h[p] + 1e-6 for ruta in plan.rutas for p, h in zip(ruta.paradas, ruta.horas_llegada,
                                                                               strict=True))
    assert plan.num_viajes >= np.ceil(pedidos["Unidades"].sum() / CAPACIDAD_POR_DEFECTO)
