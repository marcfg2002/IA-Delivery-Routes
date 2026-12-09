"""
Optimizador de rutas de reparto desde Mataró (Goals 3 y 4): el problema CVRPTW resuelto con OR-Tools.

Decide cuántos camiones salen de Mataró, a qué pedidos va cada uno y en qué orden.

Restricciones:
  - Capacidad: un camión no lleva más unidades de las que caben.
  - Caducidad: cada entrega llega antes de que caduque el producto. Con `MargenJITDias` días de
    margen y `horas_conduccion_dia` horas de volante al día, el camión puede conducir como mucho
    margen x horas_conduccion_dia horas desde Mataró hasta esa entrega (el resto del día descansa).

Objetivo, por este orden:
  1. Servir todos los pedidos que se puedan servir.
  2. Usar los menos camiones posibles (flota mínima).
  3. Recorrer los menos kilómetros.

Cómo se busca:
  1. OR-Tools (rutas) hace un plan con un coste fijo enorme por camión, para que use pocos.
  2. CP-SAT (el solver exacto de OR-Tools) comprueba si la carga cabe en un camión menos.
     Si cabe, OR-Tools rehace las rutas partiendo de ese reparto. Se repite hasta que no se
     puede quitar ningún camión. Con los pedidos reales, el paso 1 da 45 camiones y este, 44:
     CP-SAT demuestra que con 43 la carga no cabe, así que 44 es la flota mínima.

Muchos pedidos (más de `TAMANO_GRUPO`): OR-Tools empieza con un camión por pedido y el modelo crece
con el cuadrado de los pedidos (con 2.000 pedidos, solo montarlo tardaba 86 s y no daba tiempo a
servir ninguno). Por eso los pedidos se parten en grupos por zona con un barrido alrededor de Mataró
(se ordenan por el ángulo desde Mataró y se cortan en trozos seguidos) y cada grupo se resuelve
por separado. Con 133 pedidos (los reales) no se parte nada.

Los pedidos que no caben en ningún camión, o que no llegan a tiempo ni yendo solos, se apartan
antes de buscar y se devuelven en `PlanRutas.pedidos_sin_servir`.

Distancias: los km reales por carretera de OSRM (`carreteras.py`) si están todos los destinos de los
pedidos; si falta alguno (un escenario inventado, un destino nuevo), la línea recta para todo el plan,
para no mezclar. El tiempo es km / velocidad, para que la velocidad del simulador siga contando.

Varios viajes por camión (`viajes.py`): las rutas se hacen por tandas de pedidos listos a la misma
hora y después se reparten entre camiones; un camión que ha vuelto puede hacer otra ruta si sus
pedidos no esperan más de `espera_max_horas` y nada caduca.

Ejecución (desde la raíz del proyecto, con PYTHONPATH=src):
    python -m ia_delivery.optimizador [segundos de búsqueda]
"""
from __future__ import annotations

import math
import sys
import time
from dataclasses import dataclass, replace
from enum import Enum

import numpy as np
import pandas as pd
from ortools.constraint_solver import pywrapcp, routing_enums_pb2, routing_parameters_pb2
from ortools.sat.python import cp_model

from ia_delivery.carreteras import cargar_matriz_carretera
from ia_delivery.data import MATARO_LAT, MATARO_LON
from ia_delivery.distancias import ORIGEN_ETIQUETA, matriz_distancias
from ia_delivery.gold import TablaGold, leer_gold, leer_matriz_carretera
from ia_delivery.viajes import Viaje, asignar_viajes, horas_reales

CAPACIDAD_POR_DEFECTO = 20_000  # unidades; el mismo valor que la barra lateral del simulador
VELOCIDAD_KMH = 80
COSTE_KM = 1.20
TIEMPO_BUSQUEDA_S = 10
HORAS_CONDUCCION_DIA = 9  # máximo diario de conducción de un camionero en la UE (Reglamento 561/2006)

TIEMPO_TOTAL_MAX_S = 110  # RNF-1: el plan tiene que estar en menos de 2 minutos
TAMANO_GRUPO = 400  # pedidos como mucho por búsqueda de OR-Tools; con más se parten por zonas
ESPERA_MAX_HORAS = 0.0  # apartado 1.5: no dejar pedidos esperando en Mataró solo para ahorrar camiones
HORAS_CARGA = 2.0       # lo que tarda un camión en cargar el siguiente viaje en Mataró

COLUMNAS_NECESARIAS = ("IdPedido", "IdDestino", "Latitud", "Longitud", "Unidades", "MargenJITDias")

# OR-Tools solo trabaja con enteros: distancias en metros y tiempos en segundos
METROS_POR_KM = 1000
SEGUNDOS_POR_HORA = 3600
HORAS_POR_DIA = 24
INDICE_DEPOSITO = 0  # Mataró


class TipoDistancia(Enum):
    """De dónde salen los km del plan."""

    CARRETERA = "por carretera (OSRM)"
    LINEA_RECTA = "en línea recta (Haversine)"


@dataclass(frozen=True)
class Ruta:
    """El viaje de un camión: sale de Mataró, entrega sus pedidos en orden y vuelve."""

    camion: int                       # 1, 2, 3…
    paradas: tuple[int, ...]          # IdPedido en orden de visita (sin Mataró)
    horas_llegada: tuple[float, ...]  # horas de conducción desde Mataró hasta cada parada
    km: float                         # con la vuelta a Mataró
    unidades: int
    horas: float                      # horas de conducción, con la vuelta
    coste: float                      # €
    viaje: int = 1                    # 1, 2… viajes del mismo camión, por orden de salida
    salida_h: float = 0.0             # cuándo sale, en horas desde que está listo el primer pedido


@dataclass(frozen=True)
class PlanRutas:
    """El plan de reparto completo."""

    rutas: tuple[Ruta, ...]
    pedidos_sin_servir: tuple[int, ...]  # IdPedido que no caben o no llegan a tiempo ni yendo solos
    distancias: TipoDistancia | None = None  # None si no hay pedidos

    @property
    def num_camiones(self) -> int:
        """Camiones distintos que usa el plan."""
        return len({ruta.camion for ruta in self.rutas})

    @property
    def num_viajes(self) -> int:
        """Viajes del plan (un camión puede hacer varios)."""
        return len(self.rutas)

    @property
    def km_totales(self) -> float:
        """Km de todos los viajes."""
        return sum(ruta.km for ruta in self.rutas)

    @property
    def coste_total(self) -> float:
        """Coste de todos los viajes."""
        return sum(ruta.coste for ruta in self.rutas)


@dataclass(frozen=True)
class _Problema:
    """Lo que necesitan los solvers, en enteros. Nodo 0 = Mataró; nodo i = pedido i (1..n)."""

    metros: list[list[int]]
    segundos: list[list[int]]
    limites: list[int]  # segundos de conducción como mucho hasta el pedido i (posición i-1)
    unidades: list[int]
    capacidad: int

    @property
    def num_pedidos(self) -> int:
        """Pedidos del problema."""
        return len(self.unidades)

    @property
    def coste_fijo_camion(self) -> int:
        """Más metros que el recorrido más largo posible: así sacar otro camión nunca sale a cuenta.

        En cualquier plan, cada pedido sale como mucho por su tramo más largo y cada camión sale
        de Mataró como mucho por el tramo más largo desde Mataró.
        """
        tramos_desde_pedidos = sum(max(fila) for fila in self.metros[1:])
        salidas_de_mataro = self.num_pedidos * max(self.metros[INDICE_DEPOSITO])
        return tramos_desde_pedidos + salidas_de_mataro + 1

    @property
    def penalizacion_sin_servir(self) -> int:
        """Dejar un pedido sin servir cuesta más que todos los camiones juntos."""
        return self.coste_fijo_camion * (self.num_pedidos + 1)


def resolver(
    pedidos: pd.DataFrame,
    capacidad: int,
    velocidad_kmh: float = VELOCIDAD_KMH,
    coste_km: float = COSTE_KM,
    tiempo_s: int = TIEMPO_BUSQUEDA_S,
    horas_conduccion_dia: float = HORAS_CONDUCCION_DIA,
    matriz_km: pd.DataFrame | None = None,
    espera_max_horas: float = ESPERA_MAX_HORAS,
    horas_carga: float = HORAS_CARGA,
) -> PlanRutas:
    """Plan de reparto con la flota mínima que respeta la capacidad y la caducidad.

    `pedidos` es la tabla Gold de pedidos (o cualquier tabla con COLUMNAS_NECESARIAS; si trae
    `FechaListo`, cada viaje sale cuando sus pedidos están listos).
    `tiempo_s` es el límite de cada búsqueda: más tiempo, mejor plan (y más espera).
    `matriz_km` son los km entre puntos, con índice y columnas «Mataró» e IdDestino (la de
    carretera de la capa Gold, `leer_matriz_carretera`). Sin ella, se elige sola: por carretera
    si están todos los destinos y, si no, en línea recta.
    `espera_max_horas` es lo que puede esperar un pedido en Mataró a que vuelva un camión (0 por
    defecto, apartado 1.5) y `horas_carga`, lo que tarda un camión en cargar el siguiente viaje.
    """
    _validar_parametros(capacidad, velocidad_kmh, coste_km, tiempo_s, horas_conduccion_dia,
                        espera_max_horas, horas_carga)
    _validar_pedidos(pedidos)
    if pedidos.empty:
        return PlanRutas(rutas=(), pedidos_sin_servir=())

    plazo = time.monotonic() + TIEMPO_TOTAL_MAX_S - tiempo_s  # deja una búsqueda para repartir los viajes
    pedidos = pedidos.reset_index(drop=True)  # copia: la tabla original no se toca
    km, distancias = _matriz_km(pedidos, matriz_km)  # nodo 0 = Mataró, nodo i = fila i-1 de `pedidos`
    segundos = np.ceil(km / velocidad_kmh * SEGUNDOS_POR_HORA).astype(np.int64)
    margen_dias = pedidos["MargenJITDias"].to_numpy(dtype=float)
    limites = np.floor(margen_dias * horas_conduccion_dia * SEGUNDOS_POR_HORA).astype(np.int64)
    unidades = pedidos["Unidades"].to_numpy(dtype=np.int64)
    listo_h = _horas_listo(pedidos)

    # Solo se planifican los pedidos que caben en un camión y llegan a tiempo yendo solos
    servibles = np.flatnonzero((unidades <= capacidad) & (segundos[INDICE_DEPOSITO, 1:] <= limites))
    grupos = [grupo for tanda in _tandas(servibles, listo_h) for grupo in _grupos_por_zona(tanda, pedidos)]
    recorridos = []
    for i, grupo in enumerate(grupos):
        # Cada grupo tiene su parte del tiempo que queda, según cuántos pedidos lleva
        pendientes = sum(len(g) for g in grupos[i:])
        plazo_grupo = time.monotonic() + max(0.0, plazo - time.monotonic()) * len(grupo) / pendientes
        recorridos += _planificar_filas(
            grupo, km, segundos, limites, unidades, capacidad,
            max(1, round(tiempo_s * len(grupo) / len(servibles))), plazo_grupo)
    rutas = [_crear_ruta(0, filas, km, pedidos, velocidad_kmh, coste_km) for filas in recorridos]
    viajes = [
        _viaje(ruta, filas, listo_h, margen_dias, horas_conduccion_dia, espera_max_horas, horas_carga)
        for ruta, filas in zip(rutas, recorridos, strict=False)
    ]
    rutas_con_camion = _repartir_en_camiones(rutas, asignar_viajes(viajes, tiempo_s))
    servidos = {id_pedido for ruta in rutas_con_camion for id_pedido in ruta.paradas}
    sin_servir = tuple(int(p) for p in pedidos["IdPedido"] if p not in servidos)
    return PlanRutas(rutas=rutas_con_camion, pedidos_sin_servir=sin_servir, distancias=distancias)


def _horas_listo(pedidos: pd.DataFrame) -> np.ndarray:
    """Horas desde que está listo el primer pedido hasta que lo está cada uno (0 si no hay FechaListo)."""
    if "FechaListo" not in pedidos.columns:
        return np.zeros(len(pedidos))
    listo = pd.to_datetime(pedidos["FechaListo"])
    return ((listo - listo.min()) / pd.Timedelta(hours=1)).to_numpy(dtype=float)


def _tandas(filas: np.ndarray, listo_h: np.ndarray) -> list[np.ndarray]:
    """Los pedidos agrupados por la hora a la que están listos: los de una tanda pueden ir juntos
    sin que ninguno espere a otro en Mataró."""
    minutos = np.rint(listo_h[filas] * 60).astype(np.int64)
    return [filas[minutos == minuto] for minuto in np.unique(minutos)]


def _grupos_por_zona(filas: np.ndarray, pedidos: pd.DataFrame, tamano: int = TAMANO_GRUPO) -> list[np.ndarray]:
    """Parte los pedidos `filas` en grupos de como mucho `tamano` por zona (barrido alrededor de Mataró).

    Se ordenan por el ángulo de su destino visto desde Mataró y se cortan en trozos seguidos del
    mismo tamaño: así cada grupo es un «sector» y los pedidos cercanos caen en el mismo camión.
    """
    if len(filas) <= tamano:
        return [filas]
    angulo = np.arctan2(pedidos["Latitud"].to_numpy(dtype=float)[filas] - MATARO_LAT,
                        pedidos["Longitud"].to_numpy(dtype=float)[filas] - MATARO_LON)
    ordenadas = filas[np.argsort(angulo, kind="stable")]
    return list(np.array_split(ordenadas, math.ceil(len(filas) / tamano)))


def _planificar_filas(filas, km, segundos, limites, unidades, capacidad, tiempo_s, plazo) -> list[list[int]]:
    """Recorridos de los pedidos `filas` (como filas de la tabla, en orden de visita)."""
    nodos = np.concatenate([[INDICE_DEPOSITO], filas + 1])
    problema = _Problema(
        metros=np.rint(km[np.ix_(nodos, nodos)] * METROS_POR_KM).astype(np.int64).tolist(),
        segundos=segundos[np.ix_(nodos, nodos)].tolist(),
        limites=limites[filas].tolist(),
        unidades=unidades[filas].tolist(),
        capacidad=int(capacidad),
    )
    return [[int(filas[nodo - 1]) for nodo in recorrido] for recorrido in _planificar(problema, tiempo_s, plazo)]


def _viaje(ruta: Ruta, filas, listo_h, margen_dias, horas_conduccion_dia, espera_max_horas, horas_carga) -> Viaje:
    """Cuándo puede salir la ruta, lo más tarde que puede salir y cuánto ocupa el camión (horas reales).

    Lo más tarde: que ningún pedido espere más de `espera_max_horas` y que cada entrega, con los
    descansos del tacógrafo, llegue antes de que caduque (listo + margen en días × 24 h).
    """
    listos = listo_h[filas]
    caduca_h = listos + margen_dias[filas] * HORAS_POR_DIA
    llega_h = np.array([horas_reales(horas, horas_conduccion_dia) for horas in ruta.horas_llegada])
    ultima_salida = min(listos.min() + espera_max_horas, float((caduca_h - llega_h).min()))
    return Viaje(
        listo_h=float(listos.max()),
        ultima_salida_h=max(float(listos.max()), ultima_salida),
        duracion_h=horas_reales(ruta.horas, horas_conduccion_dia) + horas_carga,
    )


def _repartir_en_camiones(rutas: list[Ruta], asignaciones) -> tuple[Ruta, ...]:
    """Pone a cada ruta su camión, su número de viaje y su hora de salida. Los camiones se numeran
    por su primera salida, y los viajes de cada camión, por orden de salida."""
    numero_camion: dict[int, int] = {}
    viajes_hechos: dict[int, int] = {}
    con_camion = []
    for j in sorted(range(len(rutas)), key=lambda j: (asignaciones[j].salida_h, j)):
        camion = numero_camion.setdefault(asignaciones[j].camion, len(numero_camion) + 1)
        viajes_hechos[camion] = viajes_hechos.get(camion, 0) + 1
        con_camion.append(replace(rutas[j], camion=camion, viaje=viajes_hechos[camion],
                                  salida_h=asignaciones[j].salida_h))
    return tuple(sorted(con_camion, key=lambda ruta: (ruta.camion, ruta.viaje)))


def _comprobar(comprobaciones: tuple[tuple[bool, str], ...]) -> None:
    """Lanza ValueError con el mensaje de la primera comprobación que falla."""
    for correcto, mensaje in comprobaciones:
        if not correcto:
            raise ValueError(mensaje)


def _validar_parametros(
    capacidad: int, velocidad_kmh: float, coste_km: float, tiempo_s: int, horas_conduccion_dia: float,
    espera_max_horas: float, horas_carga: float,
) -> None:
    """Comprueba que capacidad, velocidad, coste, tiempo, horas de conducción, espera y carga tienen sentido."""
    _comprobar((
        (capacidad > 0, "La capacidad del camión tiene que ser mayor que 0."),
        (velocidad_kmh > 0, "La velocidad tiene que ser mayor que 0."),
        (coste_km >= 0, "El coste por kilómetro no puede ser negativo."),
        (tiempo_s >= 1, "El tiempo de búsqueda tiene que ser de 1 segundo como mínimo."),
        (0 < horas_conduccion_dia <= HORAS_POR_DIA, "Las horas de conducción al día tienen que estar entre 0 y 24."),
        (espera_max_horas >= 0, "La espera máxima no puede ser negativa."),
        (horas_carga >= 0, "Las horas de carga no pueden ser negativas."),
    ))


def _validar_pedidos(pedidos: pd.DataFrame) -> None:
    """Comprueba que la tabla de pedidos tiene las columnas necesarias y valores válidos."""
    faltan = [columna for columna in COLUMNAS_NECESARIAS if columna not in pedidos.columns]
    if faltan:
        raise ValueError(f"A la tabla de pedidos le faltan columnas: {', '.join(faltan)}")
    if pedidos.empty:
        return
    vacias = [columna for columna in COLUMNAS_NECESARIAS if pedidos[columna].isna().any()]
    _comprobar((
        (not vacias, f"Hay valores vacíos en: {', '.join(vacias)}"),
        (pd.api.types.is_integer_dtype(pedidos["IdPedido"]), "IdPedido tiene que ser un número entero."),
        (not pedidos["IdPedido"].duplicated().any(), "Hay IdPedido repetidos: cada pedido tiene que salir una vez."),
        (bool((pedidos["Unidades"] >= 0).all()), "Las unidades de un pedido no pueden ser negativas."),
        (bool((pedidos["MargenJITDias"] >= 0).all()), "Los días de margen no pueden ser negativos."),
        ("FechaListo" not in pedidos.columns or not pedidos["FechaListo"].isna().any(),
         "Hay pedidos sin FechaListo."),
    ))


def _matriz_km(
    pedidos: pd.DataFrame, matriz_km: pd.DataFrame | None = None,
) -> tuple[np.ndarray, TipoDistancia]:
    """Distancias en km entre Mataró (nodo 0) y cada pedido (nodo i = fila i-1), y de dónde salen.

    Las matrices dan una fila por destino; aquí se expanden a una por pedido, porque dos
    pedidos pueden ir al mismo destino (entre ellos, 0 km).
    """
    por_destino, distancias = _km_por_destino(pedidos, matriz_km)
    posicion = {etiqueta: i for i, etiqueta in enumerate(por_destino.index)}
    nodos = [posicion[ORIGEN_ETIQUETA], *(posicion[destino] for destino in pedidos["IdDestino"])]
    return por_destino.to_numpy(dtype=float)[np.ix_(nodos, nodos)], distancias


def _km_por_destino(
    pedidos: pd.DataFrame, matriz_km: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, TipoDistancia]:
    """Matriz por carretera si están todos los destinos; si no, la línea recta para todo.

    Si se pasa `matriz_km` (la de la capa Gold, como hace el simulador), se usa esa y tiene que
    tener Mataró y todos los destinos.
    """
    if matriz_km is not None:
        faltan = set(pedidos["IdDestino"]) - set(matriz_km.index)
        if faltan or ORIGEN_ETIQUETA not in matriz_km.index:
            raise ValueError(f"La matriz de km no tiene Mataró o los destinos {sorted(faltan)[:5]}.")
        return matriz_km, TipoDistancia.CARRETERA
    try:
        km_carretera, _ = cargar_matriz_carretera()
    except FileNotFoundError:
        return matriz_distancias(pedidos), TipoDistancia.LINEA_RECTA
    destinos = list(pedidos["IdDestino"].drop_duplicates())
    if not set(destinos) <= set(km_carretera.index):
        return matriz_distancias(pedidos), TipoDistancia.LINEA_RECTA
    etiquetas = [ORIGEN_ETIQUETA, *destinos]
    return km_carretera.loc[etiquetas, etiquetas], TipoDistancia.CARRETERA


def _planificar(problema: _Problema, tiempo_s: int, plazo: float) -> list[list[int]]:
    """Recorridos (listas de nodos en orden de visita) con la flota más pequeña que se encuentre.

    `plazo` es la hora (time.monotonic) a partir de la cual ya no se intenta quitar más camiones.
    """
    # Tantos camiones como pedidos: un camión por pedido siempre es un plan válido
    recorridos = _rutas(problema, problema.num_pedidos, tiempo_s)
    if recorridos is not None and _num_paradas(recorridos) < problema.num_pedidos:
        # Todos se pueden servir yendo solos: si falta alguno es que no le ha dado tiempo. Otra vez, con más.
        recorridos = _rutas(problema, problema.num_pedidos, 4 * tiempo_s)
    if recorridos is None:
        raise RuntimeError("OR-Tools no ha encontrado ningún plan de reparto.")

    minimo_por_capacidad = math.ceil(sum(problema.unidades) / problema.capacidad)
    # Cada vuelta tarda como mucho 2 búsquedas (CP-SAT y rutas); se para antes de pasarse del RNF-1
    while len(recorridos) > minimo_por_capacidad and time.monotonic() + 2 * tiempo_s <= plazo:
        reparto = _repartir_carga(problema.unidades, problema.capacidad, len(recorridos) - 1, tiempo_s)
        if reparto is None:  # la carga no cabe en un camión menos (o CP-SAT no lo ha visto a tiempo)
            break
        inicial = _ordenar_por_cercania(reparto, problema.metros)
        con_menos = _rutas(problema, len(reparto), tiempo_s, inicial=inicial)
        if con_menos is None or _num_paradas(con_menos) < _num_paradas(recorridos):
            break  # OR-Tools no encuentra rutas para todos con un camión menos
        recorridos = con_menos
    return recorridos


def _rutas(
    problema: _Problema, num_camiones: int, tiempo_s: int, inicial: list[list[int]] | None = None,
) -> list[list[int]] | None:
    """Rutas de OR-Tools con `num_camiones` camiones como máximo, partiendo de `inicial` si se da.

    Si el plan inicial no respeta la caducidad, OR-Tools busca desde cero con los mismos camiones.
    Devuelve None si no encuentra ningún plan.
    """
    gestor, modelo = _crear_modelo(problema, num_camiones)
    parametros = _parametros_busqueda(tiempo_s)
    punto_de_partida = None
    if inicial is not None:
        modelo.CloseModelWithParameters(parametros)
        punto_de_partida = modelo.ReadAssignmentFromRoutes(
            [[gestor.NodeToIndex(nodo) for nodo in recorrido] for recorrido in inicial], True)
    if punto_de_partida is None:
        solucion = modelo.SolveWithParameters(parametros)
    else:
        solucion = modelo.SolveFromAssignmentWithParameters(punto_de_partida, parametros)
    return None if solucion is None else _leer_recorridos(modelo, gestor, solucion, num_camiones)


def _crear_modelo(problema: _Problema, num_camiones: int):
    """Modelo de rutas de OR-Tools: coste por km y por camión, capacidad y caducidad."""
    gestor = pywrapcp.RoutingIndexManager(problema.num_pedidos + 1, num_camiones, INDICE_DEPOSITO)
    modelo = pywrapcp.RoutingModel(gestor)
    demandas = [0, *problema.unidades]

    def distancia(desde: int, hasta: int) -> int:
        """Metros entre dos nodos de OR-Tools."""
        return problema.metros[gestor.IndexToNode(desde)][gestor.IndexToNode(hasta)]

    def conduccion(desde: int, hasta: int) -> int:
        """Segundos de conducción entre dos nodos de OR-Tools."""
        return problema.segundos[gestor.IndexToNode(desde)][gestor.IndexToNode(hasta)]

    def demanda(indice: int) -> int:
        """Unidades del pedido de un nodo (0 en Mataró)."""
        return demandas[gestor.IndexToNode(indice)]

    modelo.SetArcCostEvaluatorOfAllVehicles(modelo.RegisterTransitCallback(distancia))
    modelo.SetFixedCostOfAllVehicles(problema.coste_fijo_camion)
    modelo.AddDimensionWithVehicleCapacity(
        modelo.RegisterUnaryTransitCallback(demanda), 0, [problema.capacidad] * num_camiones, True, "Unidades")
    # La vuelta a Mataró no caduca: el horizonte deja sitio para ella después de la última entrega
    horizonte = max(problema.limites) + max(fila[INDICE_DEPOSITO] for fila in problema.segundos)
    modelo.AddDimension(modelo.RegisterTransitCallback(conduccion), 0, horizonte, True, "Conduccion")
    tiempo = modelo.GetDimensionOrDie("Conduccion")
    for nodo, limite in enumerate(problema.limites, start=1):
        indice = gestor.NodeToIndex(nodo)
        tiempo.CumulVar(indice).SetMax(limite)
        modelo.AddDisjunction([indice], problema.penalizacion_sin_servir)
    return gestor, modelo


def _parametros_busqueda(tiempo_s: int) -> routing_parameters_pb2.RoutingSearchParameters:
    """Primera solución por cercanía y búsqueda local guiada durante tiempo_s segundos."""
    parametros = pywrapcp.DefaultRoutingSearchParameters()
    # Primera solución: ir al pedido más cercano; después mejorarla con búsqueda local guiada
    parametros.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    parametros.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    parametros.time_limit.seconds = int(tiempo_s)
    return parametros


def _leer_recorridos(modelo, gestor, solucion, num_camiones: int) -> list[list[int]]:
    """Pedidos de cada camión, en orden, a partir de la solución de OR-Tools."""
    recorridos = []
    for camion in range(num_camiones):
        nodos = []
        indice = solucion.Value(modelo.NextVar(modelo.Start(camion)))
        while not modelo.IsEnd(indice):
            nodos.append(gestor.IndexToNode(indice))
            indice = solucion.Value(modelo.NextVar(indice))
        if nodos:  # los camiones que no salen no cuentan
            recorridos.append(nodos)
    return recorridos


def _num_paradas(recorridos: list[list[int]]) -> int:
    """Paradas de todos los recorridos juntos."""
    return sum(len(recorrido) for recorrido in recorridos)


def _repartir_carga(unidades: list[int], capacidad: int, num_camiones: int, tiempo_s: int) -> list[list[int]] | None:
    """Reparte los pedidos (nodos 1..n) en `num_camiones` camiones sin pasarse de capacidad, con CP-SAT.

    Solo mira la carga, no las distancias. Devuelve None si no cabe o si CP-SAT no encuentra
    un reparto en `tiempo_s` segundos.
    """
    pedidos, camiones = range(len(unidades)), range(num_camiones)
    modelo = cp_model.CpModel()
    va = {(p, c): modelo.NewBoolVar(f"pedido{p}_camion{c}") for p in pedidos for c in camiones}
    for p in pedidos:
        modelo.AddExactlyOne(va[p, c] for c in camiones)
    for c in camiones:
        modelo.Add(sum(unidades[p] * va[p, c] for p in pedidos) <= capacidad)
    # Todos los camiones son iguales: para no probar repartos repetidos, el pedido que ocupa la
    # posición k de mayor a menor solo puede ir en los camiones 0..k
    for posicion, p in enumerate(sorted(pedidos, key=lambda p: -unidades[p])):
        for c in range(posicion + 1, num_camiones):
            modelo.Add(va[p, c] == 0)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = tiempo_s
    if solver.Solve(modelo) not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    return [[p + 1 for p in pedidos if solver.Value(va[p, c])] for c in camiones]


def _ordenar_por_cercania(reparto: list[list[int]], metros: list[list[int]]) -> list[list[int]]:
    """Ordena los pedidos de cada camión yendo siempre al más cercano: el punto de partida de OR-Tools."""
    recorridos = []
    for nodos in reparto:
        pendientes, actual, recorrido = set(nodos), INDICE_DEPOSITO, []
        while pendientes:
            actual = min(pendientes, key=metros[actual].__getitem__)
            pendientes.discard(actual)
            recorrido.append(actual)
        recorridos.append(recorrido)
    return recorridos


def _crear_ruta(camion, filas, km, pedidos, velocidad_kmh, coste_km) -> Ruta:
    """Ruta con sus cifras calculadas sobre las distancias reales (sin redondear)."""
    recorrido = [INDICE_DEPOSITO, *(fila + 1 for fila in filas), INDICE_DEPOSITO]
    tramos_km = [float(km[a, b]) for a, b in zip(recorrido, recorrido[1:], strict=False)]
    km_hasta_parada = np.cumsum(tramos_km)[:-1]
    total_km = sum(tramos_km)
    return Ruta(
        camion=camion,
        paradas=tuple(int(p) for p in pedidos["IdPedido"].iloc[filas]),
        horas_llegada=tuple(float(k) / velocidad_kmh for k in km_hasta_parada),
        km=total_km,
        unidades=int(pedidos["Unidades"].iloc[filas].sum()),
        horas=total_km / velocidad_kmh,
        coste=total_km * coste_km,
    )


def describir_plan(plan: PlanRutas, pedidos: pd.DataFrame) -> str:
    """Resumen del plan y una línea por camión con sus paradas en orden.

    Cada parada se nombra por su provincia (en la BBDD las ciudades se llaman «Ciudad 634»),
    o por su ciudad si la tabla no trae la provincia.
    """
    columna = next((c for c in ("Provincia", "Ciudad") if c in pedidos.columns), None)
    nombres = pedidos.set_index("IdPedido")[columna] if columna else pd.Series()

    def nombre(id_pedido: int) -> str:
        """Nombre del destino del pedido, o «pedido N» si no lo tiene."""
        valor = nombres.get(id_pedido)
        return str(valor) if pd.notna(valor) else f"pedido {id_pedido}"

    varios_viajes = plan.num_viajes != plan.num_camiones
    camiones = "1 camión" if plan.num_camiones == 1 else f"{plan.num_camiones} camiones"
    if varios_viajes:
        camiones += f" ({plan.num_viajes} viajes)"
    lineas = [f"Plan de reparto: {camiones}, {plan.km_totales:.1f} km, {plan.coste_total:.0f} €"]
    if plan.distancias is not None:
        lineas.append(f"Distancias {plan.distancias.value}")
    for ruta in plan.rutas:
        recorrido = " -> ".join([ORIGEN_ETIQUETA, *(nombre(p) for p in ruta.paradas), ORIGEN_ETIQUETA])
        quien = f"Camión {ruta.camion}"
        if varios_viajes:
            quien += f", viaje {ruta.viaje} (sale a las {ruta.salida_h:.1f} h)"
        lineas.append(f"{quien} ({ruta.unidades} unidades, {ruta.km:.1f} km, {ruta.horas:.1f} h): {recorrido}")
    if plan.pedidos_sin_servir:
        lineas.append("Sin servir (no caben o no llegan a tiempo): pedidos "
                      + ", ".join(str(p) for p in plan.pedidos_sin_servir))
    return "\n".join(lineas)


def main(argv: list[str]) -> None:
    """Calcula el plan de los pedidos reales y lo enseña por pantalla."""
    tiempo_s = int(argv[0]) if argv else TIEMPO_BUSQUEDA_S
    espera_max_horas = float(argv[1]) if len(argv) > 1 else ESPERA_MAX_HORAS
    pedidos = leer_gold(TablaGold.PEDIDOS)
    inicio = time.perf_counter()
    plan = resolver(pedidos, CAPACIDAD_POR_DEFECTO, tiempo_s=tiempo_s, matriz_km=leer_matriz_carretera(),
                    espera_max_horas=espera_max_horas)
    segundos = time.perf_counter() - inicio
    minimo = math.ceil(pedidos["Unidades"].sum() / CAPACIDAD_POR_DEFECTO)
    print(describir_plan(plan, pedidos))
    print(f"Mínimo teórico por capacidad: {minimo} camiones. Calculado en {segundos:.1f} s.")


if __name__ == "__main__":
    main(sys.argv[1:])
