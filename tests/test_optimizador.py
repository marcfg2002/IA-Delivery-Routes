"""Pruebas del optimizador de rutas: capacidad, caducidad y flota mínima."""
import dataclasses
import math

import pandas as pd
import pytest

import ia_delivery.optimizador as optimizador
from ia_delivery.carreteras import cargar_matriz_carretera
from ia_delivery.data import MATARO_LAT, MATARO_LON, haversine_km
from ia_delivery.distancias import ORIGEN_ETIQUETA
from ia_delivery.gold import TablaGold, leer_gold
from ia_delivery.optimizador import CAPACIDAD_POR_DEFECTO, TipoDistancia, _repartir_carga, describir_plan, resolver
from ia_delivery.viajes import horas_reales

TIEMPO_TEST_S = 1
# Los destinos inventados llevan un IdDestino que no está en la matriz por carretera,
# así que estos casos usan siempre la línea recta y no dependen del CSV de OSRM
ID_DESTINO_INVENTADO = 100_000

# Ciudades reales para que las rutas se puedan comprobar a ojo
CIUDADES = {
    "Girona": (41.9794, 2.8214),
    "Vic": (41.9301, 2.2549),
    "Barcelona": (41.3874, 2.1686),
    "Lleida": (41.6176, 0.6200),
    "Tarragona": (41.1189, 1.2445),
    "Zaragoza": (41.6488, -0.8891),
    "Valencia": (39.4699, -0.3763),
    "Sevilla": (37.3891, -5.9845),
}


def _pedidos(filas, margen_dias=7.0):
    """Tabla de pedidos con las columnas que usa el optimizador; filas = [(ciudad, unidades), ...]."""
    return pd.DataFrame(
        [
            {
                "IdPedido": id_pedido,
                "IdDestino": ID_DESTINO_INVENTADO + list(CIUDADES).index(ciudad),
                "Ciudad": ciudad,
                "Latitud": CIUDADES[ciudad][0],
                "Longitud": CIUDADES[ciudad][1],
                "Unidades": unidades,
                "MargenJITDias": margen_dias,
            }
            for id_pedido, (ciudad, unidades) in enumerate(filas, start=1)
        ]
    )


def _resolver(pedidos, capacidad=20_000, **kwargs):
    return resolver(pedidos, capacidad, tiempo_s=TIEMPO_TEST_S, **kwargs)


def _servidos(plan):
    return sorted(id_pedido for ruta in plan.rutas for id_pedido in ruta.paradas)


def _km_desde_mataro(ciudad):
    return float(haversine_km(MATARO_LAT, MATARO_LON, *CIUDADES[ciudad]))


# --- Capacidad y flota mínima -------------------------------------------------------

def test_si_todo_cabe_basta_un_camion():
    plan = _resolver(_pedidos([("Girona", 3000), ("Vic", 3000), ("Barcelona", 3000)]))

    assert plan.num_camiones == 1
    assert _servidos(plan) == [1, 2, 3]
    assert plan.pedidos_sin_servir == ()


def test_la_capacidad_obliga_a_usar_mas_camiones():
    pedidos = _pedidos([("Girona", 6000), ("Vic", 6000), ("Lleida", 6000), ("Tarragona", 6000)])

    plan = _resolver(pedidos, capacidad=12_000)

    assert plan.num_camiones == 2
    assert all(ruta.unidades <= 12_000 for ruta in plan.rutas)
    assert _servidos(plan) == [1, 2, 3, 4]


def test_busca_la_flota_minima():
    # 7000 + 3000 y 5000 + 5000: solo hay una forma de llenar 2 camiones de 10000 justos
    pedidos = _pedidos([("Girona", 7000), ("Lleida", 5000), ("Vic", 3000), ("Tarragona", 5000)])

    plan = _resolver(pedidos, capacidad=10_000)

    assert plan.num_camiones == math.ceil(pedidos["Unidades"].sum() / 10_000) == 2
    assert sorted(ruta.unidades for ruta in plan.rutas) == [10_000, 10_000]


def test_si_el_primer_plan_sobra_un_camion_cp_sat_lo_quita(monkeypatch):
    # Se fuerza que OR-Tools empiece con un camión por pedido (4): el bucle con CP-SAT
    # tiene que bajar hasta los 2 camiones que bastan por capacidad
    rutas_de_verdad = optimizador._rutas

    def primer_plan_malo(problema, num_camiones, tiempo_s, inicial=None):
        if inicial is None and num_camiones == problema.num_pedidos:
            return [[nodo] for nodo in range(1, problema.num_pedidos + 1)]
        return rutas_de_verdad(problema, num_camiones, tiempo_s, inicial)

    monkeypatch.setattr(optimizador, "_rutas", primer_plan_malo)
    pedidos = _pedidos([("Girona", 7000), ("Lleida", 5000), ("Vic", 3000), ("Tarragona", 5000)])

    plan = _resolver(pedidos, capacidad=10_000)

    assert plan.num_camiones == 2
    assert _servidos(plan) == [1, 2, 3, 4]


def test_dos_pedidos_al_mismo_destino_van_juntos_sin_km_entre_ellos():
    pedidos = _pedidos([("Lleida", 3000), ("Lleida", 3000)])

    plan = _resolver(pedidos)

    (ruta,) = plan.rutas
    assert sorted(ruta.paradas) == [1, 2]
    assert ruta.km == pytest.approx(2 * _km_desde_mataro("Lleida"))


def test_las_unidades_de_cada_ruta_son_las_de_sus_pedidos():
    pedidos = _pedidos([("Girona", 6000), ("Vic", 4000), ("Lleida", 6000), ("Tarragona", 5000)])

    plan = _resolver(pedidos, capacidad=12_000)

    unidades = pedidos.set_index("IdPedido")["Unidades"]
    for ruta in plan.rutas:
        assert ruta.unidades == sum(unidades[p] for p in ruta.paradas)


def test_los_camiones_se_numeran_desde_1():
    pedidos = _pedidos([("Girona", 6000), ("Vic", 6000), ("Lleida", 6000), ("Tarragona", 6000)])

    plan = _resolver(pedidos, capacidad=12_000)

    assert [ruta.camion for ruta in plan.rutas] == [1, 2]


def test_repartir_carga_llena_los_camiones_sin_pasarse():
    unidades = [7000, 5000, 3000, 5000]

    reparto = _repartir_carga(unidades, capacidad=10_000, num_camiones=2, tiempo_s=TIEMPO_TEST_S)

    assert sorted(nodo for camion in reparto for nodo in camion) == [1, 2, 3, 4]
    assert all(sum(unidades[nodo - 1] for nodo in camion) <= 10_000 for camion in reparto)


def test_repartir_carga_dice_que_no_cuando_no_cabe():
    # 20000 unidades no caben en un solo camión de 10000
    assert _repartir_carga([7000, 5000, 3000, 5000], 10_000, num_camiones=1, tiempo_s=TIEMPO_TEST_S) is None


def test_un_pedido_mas_grande_que_el_camion_queda_sin_servir():
    plan = _resolver(_pedidos([("Girona", 25_000), ("Vic", 5000)]), capacidad=20_000)

    assert plan.pedidos_sin_servir == (1,)
    assert _servidos(plan) == [2]


# --- Kilómetros, horas y coste ------------------------------------------------------

def test_km_horas_y_coste_de_un_viaje_de_ida_y_vuelta():
    ida_km = _km_desde_mataro("Lleida")

    plan = _resolver(_pedidos([("Lleida", 5000)]), velocidad_kmh=80, coste_km=1.20)

    (ruta,) = plan.rutas
    assert ruta.paradas == (1,)
    assert ruta.km == pytest.approx(2 * ida_km)
    assert ruta.horas == pytest.approx(2 * ida_km / 80)
    assert ruta.horas_llegada == pytest.approx((ida_km / 80,))
    assert ruta.coste == pytest.approx(2 * ida_km * 1.20)
    assert plan.km_totales == pytest.approx(ruta.km)
    assert plan.coste_total == pytest.approx(ruta.coste)


# --- Distancias ---------------------------------------------------------------------

def test_con_destinos_reales_usa_los_km_por_carretera():
    km_carretera, _ = cargar_matriz_carretera()
    pedido = leer_gold(TablaGold.PEDIDOS).head(1)
    destino = int(pedido["IdDestino"].iloc[0])

    plan = _resolver(pedido)

    assert plan.distancias is TipoDistancia.CARRETERA
    ida_y_vuelta = km_carretera.at[ORIGEN_ETIQUETA, destino] + km_carretera.at[destino, ORIGEN_ETIQUETA]
    assert plan.rutas[0].km == pytest.approx(ida_y_vuelta)


def test_si_falta_algun_destino_usa_la_linea_recta_para_todo():
    reales = leer_gold(TablaGold.PEDIDOS).head(1)[_pedidos([("Vic", 1)]).columns]
    pedidos = pd.concat([reales, _pedidos([("Girona", 3000)]).assign(IdPedido=999_999)], ignore_index=True)

    plan = _resolver(pedidos)

    assert plan.distancias is TipoDistancia.LINEA_RECTA


# --- Caducidad ----------------------------------------------------------------------

def test_la_caducidad_separa_pedidos_que_juntos_no_llegan_a_tiempo():
    # 1 día de margen y 5 h de conducción al día: cada entrega, como mucho a 5 h de Mataró.
    # Zaragoza (~3,5 h) y Valencia (~4,1 h) caben solas, pero juntas pasan de 6,5 h.
    pedidos = _pedidos([("Zaragoza", 1000), ("Valencia", 1000)], margen_dias=1)

    plan = _resolver(pedidos, horas_conduccion_dia=5)

    assert plan.num_camiones == 2
    assert all(h <= 5 for ruta in plan.rutas for h in ruta.horas_llegada)


def test_con_margen_de_sobra_los_mismos_pedidos_van_en_un_camion():
    pedidos = _pedidos([("Zaragoza", 1000), ("Valencia", 1000)], margen_dias=7)

    plan = _resolver(pedidos, horas_conduccion_dia=5)

    assert plan.num_camiones == 1


def test_un_pedido_que_no_llega_ni_yendo_solo_queda_sin_servir():
    # Sevilla está a más de 10 h de Mataró a 80 km/h; con 1 día de margen y 9 h al día no llega
    plan = _resolver(_pedidos([("Sevilla", 1000), ("Girona", 1000)], margen_dias=1), horas_conduccion_dia=9)

    assert plan.pedidos_sin_servir == (1,)
    assert _servidos(plan) == [2]


# --- Varios viajes por camión ---------------------------------------------------------

CUATRO_PEDIDOS = [("Girona", 6000), ("Vic", 6000), ("Lleida", 6000), ("Tarragona", 6000)]


def _listos_a(pedidos, horas):
    """Pone la hora a la que está listo cada pedido, contando desde el primero."""
    primero = pd.Timestamp("2026-12-11 17:26")
    return pedidos.assign(FechaListo=[primero + pd.Timedelta(hours=h) for h in horas])


def test_pedidos_listos_en_dias_distintos_comparten_camion():
    # Lleida está listo a las 0 h y Tarragona a las 72 h: el camión ha vuelto de sobra y hace los dos
    pedidos = _listos_a(_pedidos([("Lleida", 5000), ("Tarragona", 5000)]), [0, 72])

    plan = _resolver(pedidos)

    assert (plan.num_camiones, plan.num_viajes) == (1, 2)
    assert [(ruta.camion, ruta.viaje) for ruta in plan.rutas] == [(1, 1), (1, 2)]
    assert [ruta.salida_h for ruta in plan.rutas] == pytest.approx([0, 72])
    assert "viaje 2" in describir_plan(plan, pedidos)


def test_sin_espera_los_viajes_que_salen_a_la_vez_van_en_camiones_distintos():
    plan = _resolver(_pedidos(CUATRO_PEDIDOS), capacidad=12_000)  # espera 0, como dice el apartado 1.5

    assert (plan.num_camiones, plan.num_viajes) == (2, 2)


def test_con_espera_un_camion_repite_viaje():
    plan = _resolver(_pedidos(CUATRO_PEDIDOS), capacidad=12_000, espera_max_horas=48, horas_carga=2)

    assert (plan.num_camiones, plan.num_viajes) == (1, 2)
    primero, segundo = plan.rutas
    vuelta_del_primero = primero.salida_h + horas_reales(primero.horas, horas_conduccion_dia=9) + 2
    assert segundo.salida_h >= vuelta_del_primero - 1e-6
    assert segundo.salida_h <= 48 + 1e-6


def test_la_espera_nunca_deja_caducar_un_pedido():
    # 1 día de margen (24 h reales) y hasta 100 h de espera: manda la caducidad, no la espera
    plan = _resolver(_pedidos(CUATRO_PEDIDOS, margen_dias=1), capacidad=12_000, espera_max_horas=100)

    for ruta in plan.rutas:
        for horas in ruta.horas_llegada:
            assert ruta.salida_h + horas_reales(horas, horas_conduccion_dia=9) <= 24 + 1e-6


# --- Entradas -----------------------------------------------------------------------

def test_sin_pedidos_devuelve_un_plan_vacio():
    plan = _resolver(_pedidos([]).reindex(columns=_pedidos([("Vic", 1)]).columns))

    assert plan.num_camiones == 0
    assert plan.rutas == ()
    assert plan.km_totales == 0
    assert plan.coste_total == 0


def test_no_modifica_los_pedidos():
    pedidos = _pedidos([("Girona", 3000), ("Lleida", 3000)])
    copia = pedidos.copy()

    _resolver(pedidos)

    pd.testing.assert_frame_equal(pedidos, copia)


def test_el_plan_no_se_puede_modificar():
    plan = _resolver(_pedidos([("Girona", 3000)]))

    with pytest.raises(dataclasses.FrozenInstanceError):
        plan.rutas = ()
    with pytest.raises(dataclasses.FrozenInstanceError):
        plan.rutas[0].km = 0


@pytest.mark.parametrize(
    "parametro",
    [
        {"capacidad": 0},
        {"velocidad_kmh": 0},
        {"coste_km": -1},
        {"tiempo_s": 0},
        {"horas_conduccion_dia": 0},
        {"horas_conduccion_dia": 25},
        {"espera_max_horas": -1},
        {"horas_carga": -1},
    ],
)
def test_rechaza_parametros_imposibles(parametro):
    argumentos = {"capacidad": 20_000, "tiempo_s": TIEMPO_TEST_S, **parametro}

    with pytest.raises(ValueError):
        resolver(_pedidos([("Girona", 3000)]), **argumentos)


def test_avisa_si_faltan_columnas():
    pedidos = _pedidos([("Girona", 3000)]).drop(columns="MargenJITDias")

    with pytest.raises(ValueError, match="MargenJITDias"):
        _resolver(pedidos)


@pytest.mark.parametrize(
    ("cambio", "mensaje"),
    [
        (lambda p: p.assign(Unidades=[-5000, 5000]), "negativas"),
        (lambda p: p.assign(MargenJITDias=[7.0, -1.0]), "margen"),
        (lambda p: p.assign(Unidades=[5000, None]), "vacíos"),
        (lambda p: p.assign(IdPedido=[1, 1]), "repetidos"),
        (lambda p: p.assign(IdPedido=["a", "b"]), "entero"),
    ],
)
def test_rechaza_pedidos_imposibles(cambio, mensaje):
    pedidos = cambio(_pedidos([("Girona", 3000), ("Vic", 3000)]))

    with pytest.raises(ValueError, match=mensaje):
        _resolver(pedidos)


# --- Texto para la terminal ---------------------------------------------------------

def test_describir_plan_cuenta_cada_camion_y_sus_ciudades():
    pedidos = _pedidos([("Girona", 6000), ("Vic", 6000), ("Lleida", 6000), ("Tarragona", 6000)])
    plan = _resolver(pedidos, capacidad=12_000)

    texto = describir_plan(plan, pedidos)

    assert "2 camiones" in texto
    assert "Camión 1" in texto and "Camión 2" in texto
    assert all(ciudad in texto for ciudad in ("Mataró", "Girona", "Vic", "Lleida", "Tarragona"))


def test_describir_plan_prefiere_la_provincia():
    # En la BBDD las ciudades se llaman «Ciudad 634»: la provincia se entiende mejor
    pedidos = _pedidos([("Girona", 3000)]).assign(Ciudad="Ciudad 634", Provincia="Girona")
    plan = _resolver(pedidos)

    texto = describir_plan(plan, pedidos)

    assert "Mataró -> Girona -> Mataró" in texto
    assert "Ciudad 634" not in texto


# --- Pedidos reales -----------------------------------------------------------------

CAPACIDAD_REAL = 20_000  # el valor por defecto del simulador
HORAS_CONDUCCION_REAL = 9


@pytest.fixture(scope="module")
def caso_real():
    pedidos = leer_gold(TablaGold.PEDIDOS)
    plan = resolver(pedidos, CAPACIDAD_REAL, tiempo_s=3, horas_conduccion_dia=HORAS_CONDUCCION_REAL)
    return pedidos, plan


def test_pedidos_reales_cada_pedido_sale_una_sola_vez(caso_real):
    pedidos, plan = caso_real

    assert plan.distancias is TipoDistancia.CARRETERA
    assert plan.pedidos_sin_servir == ()
    assert _servidos(plan) == sorted(pedidos["IdPedido"])


def test_pedidos_reales_ningun_camion_pasa_de_la_capacidad(caso_real):
    _, plan = caso_real

    assert all(ruta.unidades <= CAPACIDAD_REAL for ruta in plan.rutas)


def test_pedidos_reales_ninguna_entrega_llega_caducada(caso_real):
    pedidos, plan = caso_real

    margen_horas = pedidos.set_index("IdPedido")["MargenJITDias"] * HORAS_CONDUCCION_REAL
    for ruta in plan.rutas:
        for id_pedido, horas in zip(ruta.paradas, ruta.horas_llegada, strict=False):
            assert horas <= margen_horas[id_pedido]


def test_pedidos_reales_no_bajan_del_minimo_teorico(caso_real):
    pedidos, plan = caso_real

    assert plan.num_camiones >= math.ceil(pedidos["Unidades"].sum() / CAPACIDAD_REAL)


def test_pedidos_reales_sin_espera_cada_camion_hace_un_viaje(caso_real):
    # Los 133 pedidos están listos a la vez y no esperan: todos los camiones salen juntos
    _, plan = caso_real

    assert plan.num_camiones == plan.num_viajes


def test_con_la_matriz_de_la_capa_gold_va_por_carretera():
    from ia_delivery.gold import leer_matriz_carretera

    pedidos = leer_gold(TablaGold.PEDIDOS)
    plan = resolver(pedidos, CAPACIDAD_POR_DEFECTO, tiempo_s=1, matriz_km=leer_matriz_carretera())
    assert plan.distancias is TipoDistancia.CARRETERA
    assert not plan.pedidos_sin_servir


def test_rechaza_una_matriz_sin_los_destinos():
    pedidos = leer_gold(TablaGold.PEDIDOS).head(3)
    with pytest.raises(ValueError, match="matriz de km"):
        matriz = pd.DataFrame([[0.0]], index=["Mataró"], columns=["Mataró"])
        resolver(pedidos, CAPACIDAD_POR_DEFECTO, tiempo_s=1, matriz_km=matriz)


# --- Muchos pedidos: grupos por zona ------------------------------------------------------------

def test_grupos_por_zona_no_parte_si_caben_en_uno():
    pedidos = _pedidos([(ciudad, 100) for ciudad in CIUDADES])
    filas = pd.Index(range(len(pedidos))).to_numpy()

    grupos = optimizador._grupos_por_zona(filas, pedidos, tamano=len(pedidos))

    assert len(grupos) == 1 and list(grupos[0]) == list(filas)


def test_grupos_por_zona_reparte_todos_sin_repetir_ni_pasarse_del_tamano():
    pedidos = _pedidos([(ciudad, 100) for ciudad in CIUDADES] * 5)
    filas = pd.Index(range(len(pedidos))).to_numpy()

    grupos = optimizador._grupos_por_zona(filas, pedidos, tamano=7)

    assert len(grupos) == math.ceil(len(pedidos) / 7)
    assert all(len(grupo) <= 7 for grupo in grupos)
    assert sorted(f for grupo in grupos for f in grupo) == list(filas)


def test_grupos_por_zona_junta_los_pedidos_de_la_misma_ciudad():
    """El barrido ordena por el ángulo desde Mataró: los pedidos de un mismo destino quedan seguidos."""
    pedidos = _pedidos([("Sevilla", 100), ("Girona", 100)] * 4)
    filas = pd.Index(range(len(pedidos))).to_numpy()

    grupos = optimizador._grupos_por_zona(filas, pedidos, tamano=4)

    assert [set(pedidos.loc[g, "Ciudad"]) for g in grupos] in ([{"Sevilla"}, {"Girona"}], [{"Girona"}, {"Sevilla"}])


def test_con_mas_pedidos_que_el_grupo_se_sirven_todos(monkeypatch):
    """Con grupos de 5, 24 pedidos se resuelven en 5 trozos y el plan sigue siendo válido."""
    monkeypatch.setattr(optimizador, "TAMANO_GRUPO", 5)
    filas = [(ciudad, 3_000) for ciudad in CIUDADES] * 3
    pedidos = _pedidos(filas)

    plan = _resolver(pedidos, capacidad=10_000)

    assert plan.pedidos_sin_servir == ()
    assert _servidos(plan) == sorted(pedidos["IdPedido"])
    assert all(ruta.unidades <= 10_000 for ruta in plan.rutas)
    assert plan.num_camiones >= math.ceil(pedidos["Unidades"].sum() / 10_000)


def test_si_a_or_tools_no_le_da_tiempo_vuelve_a_buscar(monkeypatch):
    """Si la primera búsqueda deja pedidos fuera (se le ha acabado el tiempo), se repite con más tiempo."""
    original = optimizador._rutas
    llamadas = []

    def rutas_que_se_quedan_sin_tiempo(problema, num_camiones, tiempo_s, inicial=None):
        llamadas.append(tiempo_s)
        if len(llamadas) == 1:
            return []  # como pasaba con 2.000 pedidos: no sirve ninguno
        return original(problema, num_camiones, tiempo_s, inicial)

    monkeypatch.setattr(optimizador, "_rutas", rutas_que_se_quedan_sin_tiempo)
    pedidos = _pedidos([("Girona", 1_000), ("Vic", 1_000), ("Lleida", 1_000)])

    plan = _resolver(pedidos)

    assert llamadas[1] == 4 * llamadas[0]
    assert _servidos(plan) == [1, 2, 3]
