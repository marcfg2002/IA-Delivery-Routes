"""Pruebas de la comparativa de algoritmos con un caso pequeño inventado (sin escenarios)."""
import pandas as pd
import pytest

from ia_delivery import comparativa as comp

# Mataró y cinco destinos inventados; IdDestino fuera de la matriz OSRM -> línea recta
PEDIDOS = pd.DataFrame({
    "IdPedido": [1, 2, 3, 4, 5],
    "IdDestino": [9001, 9002, 9003, 9004, 9005],
    "Latitud": [41.62, 41.65, 40.42, 40.45, 39.47],
    "Longitud": [0.62, 0.65, -3.70, -3.65, -0.38],
    "Unidades": [6000, 7000, 5000, 9000, 4000],
    "MargenJITDias": [7.0] * 5,
})


@pytest.fixture(scope="module")
def resultados():
    rapidos = tuple(a for a in comp.ALGORITMOS if a.clave != "ortools_cpsat")
    return comp.comparar(PEDIDOS, capacidad=20_000, tiempo_s=1, algoritmos=rapidos)


def test_todos_los_algoritmos_dan_planes_validos(resultados):
    assert resultados["Valido"].all(), resultados[~resultados["Valido"]]


def test_la_referencia_usa_un_camion_por_pedido(resultados):
    fila = resultados.set_index("Clave").loc["un_camion_por_pedido"]
    assert fila["Camiones"] == len(PEDIDOS)


def test_nadie_baja_del_minimo_por_capacidad(resultados):
    assert (resultados["Camiones"] >= resultados["MinimoCapacidad"]).all()


def test_clarke_wright_junta_pedidos_cercanos(resultados):
    # Lleida (1, 2) y Madrid (3, 4) caben de dos en dos: con ahorros salen menos de 5 camiones
    assert resultados.set_index("Clave").loc["clarke_wright", "Camiones"] < len(PEDIDOS)


def test_evaluar_detecta_un_plan_que_se_pasa_de_capacidad():
    problema, km = comp.problema_de(PEDIDOS, None, 20_000)
    todos_juntos = [[1, 2, 3, 4, 5]]  # 31.000 unidades en un camión de 20.000
    assert not comp.evaluar(problema, km, todos_juntos)["Valido"]


def test_evaluar_detecta_un_pedido_que_falta():
    problema, km = comp.problema_de(PEDIDOS, None, 20_000)
    assert not comp.evaluar(problema, km, [[1], [2], [3], [4]])["Valido"]


def test_evaluar_detecta_una_entrega_caducada():
    pedidos = PEDIDOS.assign(MargenJITDias=[7.0, 7.0, 0.1, 7.0, 7.0])  # el 3 caduca enseguida
    problema, km = comp.problema_de(pedidos, None, 20_000)
    assert not comp.evaluar(problema, km, [[1], [2], [3], [4], [5]])["Valido"]


def test_resumen_cuenta_en_cuantos_escenarios_gana_cada_uno():
    r = pd.DataFrame({
        "Conjunto": ["val"] * 4, "Escenario": [1, 1, 2, 2],
        "Algoritmo": ["A", "B", "A", "B"], "Familia": ["X"] * 4,
        "Camiones": [10, 11, 9, 9], "Km": [100, 90, 80, 85], "Coste": [1, 1, 1, 1],
        "Segundos": [1, 2, 1, 2], "Valido": [True] * 4, "MinimoCapacidad": [8] * 4,
    })
    tabla = comp.resumen(r, "val").set_index("Algoritmo")
    assert tabla.loc["A", "AciertoPct"] == 100 and tabla.loc["B", "AciertoPct"] == 50
    # B saca 1 camión de más en el escenario 1 y acierta en el 2: MAE 0,5 y RMSE raíz de 0,5
    assert tabla.loc["B", "MAECamiones"] == 0.5
    assert tabla.loc["B", "RMSECamiones"] == pytest.approx(0.5 ** 0.5)
    # Referencia de km: 100 en el escenario 1 (A, 10 camiones) y 80 en el 2. B: -10 % y +6,25 %
    assert tabla.loc["B", "ExcesoKmPct"] == pytest.approx((-10 + 6.25) / 2)
