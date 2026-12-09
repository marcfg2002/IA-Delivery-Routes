"""Planes guardados para los valores por defecto del simulador (data/gold/planes.parquet)."""
import pytest

from ia_delivery.gold import TablaGold, leer_gold
from ia_delivery.optimizador import CAPACIDAD_POR_DEFECTO, COSTE_KM, VELOCIDAD_KMH, PlanRutas, Ruta, TipoDistancia
from ia_delivery.planes import ESPERAS_H, clave, leer_planes, plan_a_tabla, tabla_a_planes

# Lo que sale en local con los pedidos reales (apartado 7 de la documentación)
CAMIONES_ESPERADOS = {0: 44, 12: 41, 24: 41, 48: 24}


@pytest.fixture(scope="module")
def planes():
    return leer_planes()


def test_clave_igual_aunque_el_numero_venga_con_decimales_de_mas():
    assert clave(20000, 80, 1.2000000001, 0) == clave(20000.0, 80.0, 1.2, 0.0)


def test_plan_ida_y_vuelta_por_tabla():
    plan = PlanRutas(
        rutas=(Ruta(1, (5, 7), (3.5, 6.25), 812.4, 15000, 10.2, 974.88),
               Ruta(1, (9,), (1.5,), 200.0, 3000, 3.0, 240.0, viaje=2, salida_h=14.5)),
        pedidos_sin_servir=(42,), distancias=TipoDistancia.CARRETERA)
    k = clave(20000, 80, 1.2, 12)
    assert tabla_a_planes(plan_a_tabla(plan, k)) == {k: plan}


def test_hay_un_plan_por_cada_espera_de_la_barra_lateral(planes):
    assert set(planes) == {clave(CAPACIDAD_POR_DEFECTO, VELOCIDAD_KMH, COSTE_KM, e) for e in ESPERAS_H}


@pytest.mark.parametrize("espera", ESPERAS_H)
def test_planes_guardados_validos_y_con_la_flota_minima(planes, espera):
    plan = planes[clave(CAPACIDAD_POR_DEFECTO, VELOCIDAD_KMH, COSTE_KM, espera)]
    pedidos = leer_gold(TablaGold.PEDIDOS)
    servidos = [p for ruta in plan.rutas for p in ruta.paradas]
    assert sorted(servidos) == sorted(pedidos["IdPedido"])  # todos, una vez
    assert not plan.pedidos_sin_servir
    assert all(ruta.unidades <= CAPACIDAD_POR_DEFECTO for ruta in plan.rutas)
    assert plan.num_camiones == CAMIONES_ESPERADOS[espera]


def test_con_coste_cambia_solo_el_coste():
    from ia_delivery.planes import con_coste

    plan = PlanRutas(rutas=(Ruta(1, (5,), (3.5,), 100.0, 1000, 2.0, 120.0),), pedidos_sin_servir=())
    otro = con_coste(plan, 1.5)
    assert otro.rutas[0].coste == pytest.approx(150.0)
    assert otro.rutas[0].paradas == plan.rutas[0].paradas and otro.rutas[0].km == 100.0


def test_los_planes_guardados_tienen_todos_sus_tramos_por_carretera(planes):
    """Con los valores por defecto el mapa no pide nada a OSRM (en Render no responde)."""
    from ia_delivery.distancias import ORIGEN_ETIQUETA
    from ia_delivery.trazados import indice_tramos

    tramos = indice_tramos(leer_gold(TablaGold.TRAMOS_CARRETERA))
    destino = leer_gold(TablaGold.PEDIDOS).set_index("IdPedido")["IdDestino"]
    faltan = set()
    for plan in planes.values():
        for ruta in plan.rutas:
            paradas = [ORIGEN_ETIQUETA, *(str(int(destino[p])) for p in ruta.paradas), ORIGEN_ETIQUETA]
            for a, b in zip(paradas, paradas[1:], strict=False):
                if a != b and (a, b) not in tramos and (b, a) not in tramos:
                    faltan.add((a, b))
    assert not faltan, f"faltan tramos: {sorted(faltan)}"
