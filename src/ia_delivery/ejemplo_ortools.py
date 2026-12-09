"""
Ejemplo mínimo de OR-Tools: un camión sale de Mataró, visita 5 destinos inventados y vuelve.

Con un solo camión y sin capacidad ni caducidad es el problema del viajante (TSP), el caso
más sencillo del CVRPTW que tendremos que resolver. Sirve para comprobar que OR-Tools
funciona y para tener a mano su estructura básica: gestor de índices, función de distancia,
parámetros de búsqueda y lectura de la solución.

Ejecución (desde la raíz del proyecto, con PYTHONPATH=src):
    python -m ia_delivery.ejemplo_ortools
"""
from __future__ import annotations

from dataclasses import dataclass

from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from ia_delivery.data import MATARO_LAT, MATARO_LON, haversine_km

# Cada punto es (nombre, latitud, longitud). El 0 es el depósito.
DEPOSITO = ("Mataró (sede)", MATARO_LAT, MATARO_LON)
# Clientes inventados, situados en ciudades reales para poder comprobar la ruta a ojo
DESTINOS_INVENTADOS = (
    ("Cliente A · Girona", 41.9794, 2.8214),
    ("Cliente B · Vic", 41.9301, 2.2549),
    ("Cliente C · Lleida", 41.6176, 0.6200),
    ("Cliente D · Tarragona", 41.1189, 1.2445),
    ("Cliente E · Barcelona", 41.3874, 2.1686),
)

NUM_CAMIONES = 1
INDICE_DEPOSITO = 0
METROS_POR_KM = 1000  # OR-Tools solo trabaja con enteros: las distancias van en metros
TIEMPO_BUSQUEDA_S = 1


@dataclass(frozen=True)
class Ruta:
    """Ruta del ejemplo: paradas en orden y distancia total."""
    paradas: tuple[int, ...]  # índices de los puntos; empieza y acaba en el depósito
    distancia_km: float


def matriz_distancias_m(puntos) -> list[list[int]]:
    """Distancia en línea recta (Haversine) entre cada par de puntos, en metros enteros."""
    return [
        [int(round(haversine_km(lat1, lon1, lat2, lon2) * METROS_POR_KM)) for _, lat2, lon2 in puntos]
        for _, lat1, lon1 in puntos
    ]


def _parametros_busqueda(tiempo_s: int):
    """Primera solución por cercanía y búsqueda local guiada durante tiempo_s segundos."""
    parametros = pywrapcp.DefaultRoutingSearchParameters()
    # Primera solución: ir siempre al punto más cercano; después mejorarla con búsqueda local
    parametros.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    parametros.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    parametros.time_limit.seconds = tiempo_s
    return parametros


def resolver_ruta(matriz_m: list[list[int]], tiempo_s: int = TIEMPO_BUSQUEDA_S) -> Ruta:
    """Ruta más corta que sale del depósito, pasa una vez por cada destino y vuelve."""
    gestor = pywrapcp.RoutingIndexManager(len(matriz_m), NUM_CAMIONES, INDICE_DEPOSITO)
    modelo = pywrapcp.RoutingModel(gestor)

    def distancia(desde: int, hasta: int) -> int:
        # OR-Tools usa índices internos; el gestor los traduce a nuestros puntos
        """Metros entre dos nodos de OR-Tools."""
        return matriz_m[gestor.IndexToNode(desde)][gestor.IndexToNode(hasta)]

    modelo.SetArcCostEvaluatorOfAllVehicles(modelo.RegisterTransitCallback(distancia))

    solucion = modelo.SolveWithParameters(_parametros_busqueda(tiempo_s))
    if solucion is None:
        raise RuntimeError("OR-Tools no ha encontrado ninguna ruta")

    paradas = []
    indice = modelo.Start(0)
    while not modelo.IsEnd(indice):
        paradas.append(gestor.IndexToNode(indice))
        indice = solucion.Value(modelo.NextVar(indice))
    paradas.append(gestor.IndexToNode(indice))
    return Ruta(tuple(paradas), solucion.ObjectiveValue() / METROS_POR_KM)


def describir_ruta(ruta: Ruta, puntos, matriz_m: list[list[int]]) -> str:
    """Un tramo por línea y la distancia total."""
    tramos = zip(ruta.paradas, ruta.paradas[1:], strict=False)
    lineas = [
        f"{n}. {puntos[a][0]} -> {puntos[b][0]}: {matriz_m[a][b] / METROS_POR_KM:.1f} km"
        for n, (a, b) in enumerate(tramos, start=1)
    ]
    lineas.append(f"Total: {ruta.distancia_km:.1f} km")
    return "\n".join(lineas)


def main() -> None:
    """Resuelve el ejemplo con destinos inventados y enseña la ruta."""
    puntos = (DEPOSITO, *DESTINOS_INVENTADOS)
    matriz = matriz_distancias_m(puntos)
    ruta = resolver_ruta(matriz)
    print(f"Ruta de {NUM_CAMIONES} camión desde Mataró ({len(DESTINOS_INVENTADOS)} destinos inventados):")
    print(describir_ruta(ruta, puntos, matriz))


if __name__ == "__main__":
    main()
