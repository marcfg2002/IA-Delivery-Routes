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

Los pedidos que no caben en ningún camión, o que no llegan a tiempo ni yendo solos, se apartan
antes de buscar y se devuelven en `PlanRutas.pedidos_sin_servir`.

Distancias: los km reales por carretera de OSRM (`carreteras.py`) si están todos los destinos de los
pedidos; si falta alguno (un escenario inventado, un destino nuevo), la línea recta para todo el plan,
para no mezclar. El tiempo es km / velocidad, para que la velocidad del simulador siga contando.

Ejecución (desde la raíz del proyecto, con PYTHONPATH=src):
    python -m ia_delivery.optimizador [segundos de búsqueda]
"""
from __future__ import annotations

import math
import sys
import time
from dataclasses import dataclass
from enum import Enum

import numpy as np
import pandas as pd
from ortools.constraint_solver import pywrapcp, routing_enums_pb2, routing_parameters_pb2
from ortools.sat.python import cp_model

from ia_delivery.carreteras import cargar_matriz_carretera
from ia_delivery.distancias import ORIGEN_ETIQUETA, matriz_distancias
from ia_delivery.gold import TablaGold, leer_gold, leer_matriz_carretera

CAPACIDAD_POR_DEFECTO = 20_000  # unidades; el mismo valor que la barra lateral del simulador
VELOCIDAD_KMH = 80
COSTE_KM = 1.20
TIEMPO_BUSQUEDA_S = 10
HORAS_CONDUCCION_DIA = 9  # máximo diario de conducción de un camionero en la UE (Reglamento 561/2006)

TIEMPO_TOTAL_MAX_S = 110  # RNF-1: el plan tiene que estar en menos de 2 minutos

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


@dataclass(frozen=True)
class PlanRutas:
    """El plan de reparto completo."""

    rutas: tuple[Ruta, ...]
    pedidos_sin_servir: tuple[int, ...]  # IdPedido que no caben o no llegan a tiempo ni yendo solos
    distancias: TipoDistancia | None = None  # None si no hay pedidos

    @property
    def num_camiones(self) -> int:
        return len(self.rutas)

    @property
    def km_totales(self) -> float:
        return sum(ruta.km for ruta in self.rutas)

    @property
    def coste_total(self) -> float:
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
) -> PlanRutas:
    """Plan de reparto con la flota mínima que respeta la capacidad y la caducidad.

    `pedidos` es la tabla Gold de pedidos (o cualquier tabla con COLUMNAS_NECESARIAS).
    `tiempo_s` es el límite de cada búsqueda: más tiempo, mejor plan (y más espera).
    `matriz_km` son los km entre puntos, con índice y columnas «Mataró» e IdDestino (la de
    carretera de la capa Gold, `leer_matriz_carretera`). Sin ella, se elige sola: por carretera
    si están todos los destinos y, si no, en línea recta.
    """
    _validar_parametros(capacidad, velocidad_kmh, coste_km, tiempo_s, horas_conduccion_dia)
    _validar_pedidos(pedidos)
    if pedidos.empty:
        return PlanRutas(rutas=(), pedidos_sin_servir=())

    pedidos = pedidos.reset_index(drop=True)  # copia: la tabla original no se toca
    km, distancias = _matriz_km(pedidos, matriz_km)  # nodo 0 = Mataró, nodo i = fila i-1 de `pedidos`
    segundos = np.ceil(km / velocidad_kmh * SEGUNDOS_POR_HORA).astype(np.int64)
    margen_horas = pedidos["MargenJITDias"].to_numpy(dtype=float) * horas_conduccion_dia
    limites = np.floor(margen_horas * SEGUNDOS_POR_HORA).astype(np.int64)
    unidades = pedidos["Unidades"].to_numpy(dtype=np.int64)

    # Solo se planifican los pedidos que caben en un camión y llegan a tiempo yendo solos
    filas = np.flatnonzero((unidades <= capacidad) & (segundos[INDICE_DEPOSITO, 1:] <= limites))
    nodos = np.concatenate([[INDICE_DEPOSITO], filas + 1])
    problema = _Problema(
        metros=np.rint(km[np.ix_(nodos, nodos)] * METROS_POR_KM).astype(np.int64).tolist(),
        segundos=segundos[np.ix_(nodos, nodos)].tolist(),
        limites=limites[filas].tolist(),
        unidades=unidades[filas].tolist(),
        capacidad=int(capacidad),
    )
    recorridos = _planificar(problema, tiempo_s) if filas.size else []

    rutas = tuple(
        _crear_ruta(camion, [int(filas[nodo - 1]) for nodo in recorrido], km, pedidos, velocidad_kmh, coste_km)
        for camion, recorrido in enumerate(recorridos, start=1)
    )
    servidos = {id_pedido for ruta in rutas for id_pedido in ruta.paradas}
    sin_servir = tuple(int(p) for p in pedidos["IdPedido"] if p not in servidos)
    return PlanRutas(rutas=rutas, pedidos_sin_servir=sin_servir, distancias=distancias)


def _comprobar(comprobaciones: tuple[tuple[bool, str], ...]) -> None:
    for correcto, mensaje in comprobaciones:
        if not correcto:
            raise ValueError(mensaje)


def _validar_parametros(
    capacidad: int, velocidad_kmh: float, coste_km: float, tiempo_s: int, horas_conduccion_dia: float,
) -> None:
    _comprobar((
        (capacidad > 0, "La capacidad del camión tiene que ser mayor que 0."),
        (velocidad_kmh > 0, "La velocidad tiene que ser mayor que 0."),
        (coste_km >= 0, "El coste por kilómetro no puede ser negativo."),
        (tiempo_s >= 1, "El tiempo de búsqueda tiene que ser de 1 segundo como mínimo."),
        (0 < horas_conduccion_dia <= HORAS_POR_DIA, "Las horas de conducción al día tienen que estar entre 0 y 24."),
    ))


def _validar_pedidos(pedidos: pd.DataFrame) -> None:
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


def _planificar(problema: _Problema, tiempo_s: int) -> list[list[int]]:
    """Recorridos (listas de nodos en orden de visita) con la flota más pequeña que se encuentre."""
    inicio = time.monotonic()
    # Tantos camiones como pedidos: un camión por pedido siempre es un plan válido
    recorridos = _rutas(problema, problema.num_pedidos, tiempo_s)
    if recorridos is None:
        raise RuntimeError("OR-Tools no ha encontrado ningún plan de reparto.")

    minimo_por_capacidad = math.ceil(sum(problema.unidades) / problema.capacidad)
    # Cada vuelta tarda como mucho 2 búsquedas (CP-SAT y rutas); se para antes de pasarse del RNF-1
    while (len(recorridos) > minimo_por_capacidad
           and time.monotonic() - inicio + 2 * tiempo_s <= TIEMPO_TOTAL_MAX_S):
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
        return problema.metros[gestor.IndexToNode(desde)][gestor.IndexToNode(hasta)]

    def conduccion(desde: int, hasta: int) -> int:
        return problema.segundos[gestor.IndexToNode(desde)][gestor.IndexToNode(hasta)]

    def demanda(indice: int) -> int:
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
    parametros = pywrapcp.DefaultRoutingSearchParameters()
    # Primera solución: ir al pedido más cercano; después mejorarla con búsqueda local guiada
    parametros.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    parametros.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    parametros.time_limit.seconds = int(tiempo_s)
    return parametros


def _leer_recorridos(modelo, gestor, solucion, num_camiones: int) -> list[list[int]]:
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
    tramos_km = [float(km[a, b]) for a, b in zip(recorrido, recorrido[1:])]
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
        valor = nombres.get(id_pedido)
        return str(valor) if pd.notna(valor) else f"pedido {id_pedido}"

    camiones = "1 camión" if plan.num_camiones == 1 else f"{plan.num_camiones} camiones"
    lineas = [f"Plan de reparto: {camiones}, {plan.km_totales:.1f} km, {plan.coste_total:.0f} €"]
    if plan.distancias is not None:
        lineas.append(f"Distancias {plan.distancias.value}")
    for ruta in plan.rutas:
        recorrido = " -> ".join([ORIGEN_ETIQUETA, *(nombre(p) for p in ruta.paradas), ORIGEN_ETIQUETA])
        lineas.append(
            f"Camión {ruta.camion} ({ruta.unidades} unidades, {ruta.km:.1f} km, {ruta.horas:.1f} h): {recorrido}")
    if plan.pedidos_sin_servir:
        lineas.append("Sin servir (no caben o no llegan a tiempo): pedidos "
                      + ", ".join(str(p) for p in plan.pedidos_sin_servir))
    return "\n".join(lineas)


def main(argv: list[str]) -> None:
    tiempo_s = int(argv[0]) if argv else TIEMPO_BUSQUEDA_S
    pedidos = leer_gold(TablaGold.PEDIDOS)
    inicio = time.perf_counter()
    plan = resolver(pedidos, CAPACIDAD_POR_DEFECTO, tiempo_s=tiempo_s, matriz_km=leer_matriz_carretera())
    segundos = time.perf_counter() - inicio
    minimo = math.ceil(pedidos["Unidades"].sum() / CAPACIDAD_POR_DEFECTO)
    print(describir_plan(plan, pedidos))
    print(f"Mínimo teórico por capacidad: {minimo} camiones. Calculado en {segundos:.1f} s.")


if __name__ == "__main__":
    main(sys.argv[1:])
