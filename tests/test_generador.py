import numpy as np
import pandas as pd
import pytest

from ia_delivery.data import PROCESSED_DIR, build_orders, load_tables
from ia_delivery.generador import (
    GeneradorConfig,
    cargar_escenario,
    generar_dataset,
    iterar_escenarios,
    particionar,
    perfil_real,
)

CFG = GeneradorConfig(n_pedidos=500, n_escenarios=10, lineas_por_pedido=8, seed=7)


@pytest.fixture(scope="module")
def base_dir(tmp_path_factory):
    """BBDD real en miniatura, para que el test no dependa de data/processed."""
    d = tmp_path_factory.mktemp("base")
    rng = np.random.default_rng(0)
    pd.DataFrame({"IdProvincia": [1, 2], "Nombre": ["A", "B"]}).to_csv(d / "Provincias.csv", index=False)
    pd.DataFrame({"IdCliente": range(1, 21), "Nombre": "c", "CIF": "x", "Telefono": "1", "Email": "e"}
                 ).to_csv(d / "Clientes.csv", index=False)
    pd.DataFrame({
        "IdDestino": range(1, 31), "Direccion": "d", "Ciudad": "c", "IdProvincia": 1, "Pais": "España",
        "CodigoPostal": "1", "Latitud": rng.uniform(36, 43, 30), "Longitud": rng.uniform(-8, 3, 30),
    }).to_csv(d / "Destinos.csv", index=False)
    pd.DataFrame({
        "IdProducto": range(1, 41), "Nombre": "p", "PrecioVenta": 5.0,
        "TiempoFabricacionMedioDias": rng.integers(1, 16, 40), "CaducidadDias": rng.choice([7, 15, 90], 40),
    }).to_csv(d / "Productos.csv", index=False)
    pd.DataFrame({"IdPedido": [1, 2], "FechaPedido": ["2026-11-25 17:26:37"] * 2,
                  "IdCliente": [1, 2], "IdDestino": [1, 2]}).to_csv(d / "Pedidos.csv", index=False)
    pd.DataFrame({"IdPedido": [1, 1, 2, 2], "NumeroLinea": [1, 2, 1, 2], "IdProducto": [1, 2, 3, 4],
                  "Cantidad": [5, 20, 100, 3]}).to_csv(d / "LineasPedido.csv", index=False)
    return d


@pytest.fixture(scope="module")
def dataset(tmp_path_factory, base_dir):
    out = tmp_path_factory.mktemp("synthetic")
    return out, generar_dataset(out, CFG, base_dir)


def test_particion_disjunta_y_completa():
    p = particionar(100, 0.7, 0.15, np.random.default_rng(0))
    todos = np.concatenate(list(p.values()))
    assert len(todos) == 100 and set(todos) == set(range(1, 101))
    assert (len(p["train"]), len(p["val"]), len(p["test"])) == (70, 15, 15)


def test_particion_fracciones_invalidas():
    with pytest.raises(ValueError):
        particionar(10, 0.8, 0.3, np.random.default_rng(0))


def test_manifiesto_cubre_todos_los_escenarios(dataset):
    _, m = dataset
    assert sorted(m["Escenario"]) == list(range(1, CFG.n_escenarios + 1))
    assert set(m["Split"]) == {"train", "val", "test"}


def test_escenario_500_pedidos_simultaneos_e_integridad(dataset):
    out, m = dataset
    t = cargar_escenario(out, m.loc[0, "Split"], m.loc[0, "Escenario"])
    assert len(t["Pedidos"]) == 500
    assert t["Pedidos"]["FechaPedido"].nunique() == 1
    assert t["Pedidos"]["IdPedido"].is_unique
    # claves foráneas válidas
    assert set(t["Pedidos"]["IdDestino"]) <= set(t["Destinos"]["IdDestino"])
    assert set(t["Pedidos"]["IdCliente"]) <= set(t["Clientes"]["IdCliente"])
    assert set(t["LineasPedido"]["IdProducto"]) <= set(t["Productos"]["IdProducto"])
    # 8 líneas por pedido, sin repetir producto dentro del pedido
    assert (t["LineasPedido"].groupby("IdPedido").size() == 8).all()
    assert not t["LineasPedido"].duplicated(["IdPedido", "IdProducto"]).any()


def test_cantidades_proceden_de_la_bbdd_real(dataset, base_dir):
    out, m = dataset
    reales = set(load_tables(base_dir)["LineasPedido"]["Cantidad"])
    t = cargar_escenario(out, m.loc[0, "Split"], m.loc[0, "Escenario"])
    assert set(t["LineasPedido"]["Cantidad"]) <= reales


def test_escenarios_distintos_entre_si(dataset):
    out, m = dataset
    a = cargar_escenario(out, m.loc[0, "Split"], m.loc[0, "Escenario"])["Pedidos"]
    b = cargar_escenario(out, m.loc[1, "Split"], m.loc[1, "Escenario"])["Pedidos"]
    assert not a["IdDestino"].equals(b["IdDestino"])


def test_compatible_con_build_orders(dataset):
    out, m = dataset
    o = build_orders(cargar_escenario(out, m.loc[0, "Split"], m.loc[0, "Escenario"]))
    assert len(o) == 500
    assert o[["DistanciaKm", "MargenDias", "Unidades"]].notna().all().all()


def test_reproducible_con_misma_semilla(dataset, base_dir, tmp_path):
    out, m = dataset
    generar_dataset(tmp_path, CFG, base_dir)
    a = cargar_escenario(out, m.loc[0, "Split"], m.loc[0, "Escenario"])["LineasPedido"]
    b = cargar_escenario(tmp_path, m.loc[0, "Split"], m.loc[0, "Escenario"])["LineasPedido"]
    pd.testing.assert_frame_equal(a, b)


def test_lineas_por_pedido_mayor_que_catalogo(base_dir, tmp_path):
    with pytest.raises(ValueError):
        generar_dataset(tmp_path, GeneradorConfig(lineas_por_pedido=999, n_escenarios=3), base_dir)


@pytest.mark.skipif(not (PROCESSED_DIR / "Pedidos.csv").exists(), reason="sin data/processed")
def test_perfil_real_detecta_lineas_por_pedido():
    assert perfil_real(load_tables())["lineas_por_pedido"] >= 1


def test_iterar_escenarios_da_los_mismos_que_se_guardan(dataset, base_dir):
    """La comparativa de algoritmos usa iterar_escenarios sin escribir en disco: tienen que ser
    exactamente los mismos escenarios que guarda generar_dataset."""
    out, _ = dataset
    tablas = load_tables(base_dir)
    for split, idx, esc in iterar_escenarios(tablas, CFG):
        guardado = cargar_escenario(out, split, idx)
        pd.testing.assert_frame_equal(esc["Pedidos"].reset_index(drop=True),
                                      guardado["Pedidos"].reset_index(drop=True), check_dtype=False)
        pd.testing.assert_frame_equal(esc["LineasPedido"].reset_index(drop=True),
                                      guardado["LineasPedido"].reset_index(drop=True), check_dtype=False)
