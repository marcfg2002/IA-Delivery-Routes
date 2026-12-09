"""Comparativa de algoritmos de rutas: ¿por qué usamos OR-Tools + CP-SAT?

Todos los algoritmos resuelven el mismo problema que el optimizador (`optimizador.py`): repartir
los pedidos en camiones que salen de Mataró, sin pasarse de capacidad y sin que ninguna entrega
llegue caducada (horas de conducción hasta la parada <= días de margen x 9 h). Cada camión hace un
viaje (espera 0, apartado 1.5). Se comparan con las mismas reglas y la misma comprobación final:

    Referencia
      un_camion_por_pedido      lo peor razonable: cada pedido en su camión
    Heurísticas clásicas (programadas por nosotros)
      vecino_mas_cercano        cada camión va al pedido más cercano que aún quepa y llegue a tiempo
      clarke_wright             algoritmo de ahorros de Clarke y Wright (1964): junta rutas si ahorra km
      barrido                   ordena los pedidos por ángulo alrededor de Mataró y llena camiones
    OR-Tools, solo la primera solución (sin mejorarla)
      ortools_cheapest_arc, ortools_savings, ortools_insercion
    OR-Tools con metaheurística (mismo tiempo de búsqueda para todas)
      ortools_gls (Guided Local Search), ortools_recocido (Simulated Annealing), ortools_tabu
    El nuestro
      ortools_cpsat             GLS + CP-SAT para quitar camiones (lo que usa `resolver`)

Para no elegir con los mismos datos con los que se da el resultado, se usa la partición del
generador de Javier: se elige con los escenarios de validación y se confirma con los de prueba
(y con los 133 pedidos reales).

Uso:
    python -m ia_delivery.comparativa          # validación y prueba (tarda; deja CSV y gráficos)
    python -m ia_delivery.comparativa 3        # solo 3 escenarios de cada, para probar
"""

from __future__ import annotations

import math
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from ortools.constraint_solver import pywrapcp, routing_enums_pb2  # noqa: E402

from ia_delivery.data import MATARO_LAT, MATARO_LON, ROOT, build_orders, load_tables  # noqa: E402
from ia_delivery.generador import iterar_escenarios  # noqa: E402
from ia_delivery.gold import TablaGold, leer_gold, leer_matriz_carretera  # noqa: E402
from ia_delivery.optimizador import (  # noqa: E402
    CAPACIDAD_POR_DEFECTO,
    COSTE_KM,
    HORAS_CONDUCCION_DIA,
    INDICE_DEPOSITO,
    METROS_POR_KM,
    SEGUNDOS_POR_HORA,
    VELOCIDAD_KMH,
    _crear_modelo,
    _leer_recorridos,
    _matriz_km,
    _planificar,
    _Problema,
)

TIEMPO_S = 10  # tiempo de búsqueda de cada algoritmo que busca (metaheurísticas y el nuestro)
CARPETA = ROOT / "docs" / "img" / "comparativa"
CSV_RESULTADOS = ROOT / "data" / "processed" / "comparativa_algoritmos.csv"

Recorridos = list[list[int]]  # nodos 1..n en orden de visita, uno por camión


# --- El problema, igual que lo monta el optimizador --------------------------------------------

def problema_de(pedidos: pd.DataFrame, matriz_km: pd.DataFrame | None, capacidad: int) -> tuple[_Problema, np.ndarray]:
    """El `_Problema` del optimizador para estos pedidos y la matriz de km (nodo 0 = Mataró)."""
    pedidos = pedidos.reset_index(drop=True)
    km, _ = _matriz_km(pedidos, matriz_km)
    segundos = np.ceil(km / VELOCIDAD_KMH * SEGUNDOS_POR_HORA).astype(np.int64)
    limites = np.floor(pedidos["MargenJITDias"].to_numpy(float) * HORAS_CONDUCCION_DIA
                       * SEGUNDOS_POR_HORA).astype(np.int64)
    problema = _Problema(
        metros=np.rint(km * METROS_POR_KM).astype(np.int64).tolist(),
        segundos=segundos.tolist(),
        limites=limites.tolist(),
        unidades=pedidos["Unidades"].to_numpy(np.int64).tolist(),
        capacidad=int(capacidad),
    )
    return problema, km


def _cabe(problema: _Problema, recorrido: list[int]) -> bool:
    """¿Este recorrido respeta la capacidad y llega a tiempo a todas sus paradas?"""
    if sum(problema.unidades[n - 1] for n in recorrido) > problema.capacidad:
        return False
    t, anterior = 0, INDICE_DEPOSITO
    for nodo in recorrido:
        t += problema.segundos[anterior][nodo]
        if t > problema.limites[nodo - 1]:
            return False
        anterior = nodo
    return True


# --- Heurísticas clásicas -----------------------------------------------------------------------

def un_camion_por_pedido(problema: _Problema, tiempo_s: int) -> Recorridos:
    """Algoritmo de referencia: un camión para cada pedido."""
    return [[n] for n in range(1, problema.num_pedidos + 1)]


def vecino_mas_cercano(problema: _Problema, tiempo_s: int) -> Recorridos:
    """Cada camión sale de Mataró y va siempre al pedido pendiente más cercano que quepa y llegue."""
    pendientes = set(range(1, problema.num_pedidos + 1))
    recorridos = []
    while pendientes:
        recorrido, carga, t, actual = [], 0, 0, INDICE_DEPOSITO
        while True:
            candidatos = [
                n for n in pendientes
                if carga + problema.unidades[n - 1] <= problema.capacidad
                and t + problema.segundos[actual][n] <= problema.limites[n - 1]
            ]
            if not candidatos:
                break
            siguiente = min(candidatos, key=lambda n: problema.metros[actual][n])
            recorrido.append(siguiente)
            carga += problema.unidades[siguiente - 1]
            t += problema.segundos[actual][siguiente]
            actual = siguiente
            pendientes.remove(siguiente)
        recorridos.append(recorrido)
    return recorridos


def clarke_wright(problema: _Problema, tiempo_s: int) -> Recorridos:
    """Algoritmo de ahorros: empieza con un camión por pedido y une rutas por sus extremos
    mientras el ahorro de km sea positivo y la ruta unida siga siendo válida."""
    m = problema.metros
    rutas = {n: [n] for n in range(1, problema.num_pedidos + 1)}  # id de ruta -> nodos
    ruta_de = {n: n for n in rutas}
    ahorros = sorted(
        ((m[INDICE_DEPOSITO][i] + m[j][INDICE_DEPOSITO] - m[i][j], i, j)
         for i in range(1, problema.num_pedidos + 1) for j in range(1, problema.num_pedidos + 1) if i != j),
        reverse=True,
    )
    for ahorro, i, j in ahorros:
        if ahorro <= 0:
            break
        ri, rj = ruta_de[i], ruta_de[j]
        # i tiene que ser el último de su ruta y j el primero de la suya
        if ri == rj or rutas[ri][-1] != i or rutas[rj][0] != j:
            continue
        unida = rutas[ri] + rutas[rj]
        if not _cabe(problema, unida):
            continue
        rutas[ri] = unida
        for n in rutas.pop(rj):
            ruta_de[n] = ri
    return list(rutas.values())


def barrido(problema: _Problema, tiempo_s: int, angulos: np.ndarray | None = None) -> Recorridos:
    """Sweep: ordena los pedidos por el ángulo que forman con Mataró y los va metiendo en camiones;
    dentro de cada camión, del más cercano al más lejano."""
    if angulos is None:
        raise ValueError("El barrido necesita las coordenadas de los pedidos.")
    orden = list(np.argsort(angulos) + 1)
    recorridos, actual = [], []
    for nodo in orden:
        prueba = sorted(actual + [nodo], key=lambda n: problema.metros[INDICE_DEPOSITO][n])
        if _cabe(problema, prueba):
            actual = prueba
        else:
            recorridos.append(actual)
            actual = [nodo]
    if actual:
        recorridos.append(actual)
    return recorridos


# --- OR-Tools -----------------------------------------------------------------------------------

def _ortools(problema: _Problema, tiempo_s: int, primera, metaheuristica=None) -> Recorridos:
    """El mismo modelo que el optimizador, con otra estrategia de búsqueda y sin CP-SAT."""
    gestor, modelo = _crear_modelo(problema, problema.num_pedidos)
    parametros = pywrapcp.DefaultRoutingSearchParameters()
    parametros.first_solution_strategy = primera
    if metaheuristica is None:
        parametros.solution_limit = 1  # solo la primera solución, sin mejorarla
    else:
        parametros.local_search_metaheuristic = metaheuristica
    parametros.time_limit.seconds = int(tiempo_s)
    solucion = modelo.SolveWithParameters(parametros)
    return [] if solucion is None else _leer_recorridos(modelo, gestor, solucion, problema.num_pedidos)


_FS = routing_enums_pb2.FirstSolutionStrategy
_LS = routing_enums_pb2.LocalSearchMetaheuristic


def ortools_cpsat(problema: _Problema, tiempo_s: int) -> Recorridos:
    """Lo que hace `resolver`: GLS y CP-SAT para ir quitando camiones."""
    return _planificar(problema, tiempo_s, time.monotonic() + 11 * tiempo_s)


@dataclass(frozen=True)
class Algoritmo:
    """Un algoritmo de la comparativa: clave, nombre, familia y la función que lo resuelve."""
    clave: str
    nombre: str
    familia: str
    funcion: Callable[..., Recorridos]


ALGORITMOS: tuple[Algoritmo, ...] = (
    Algoritmo("un_camion_por_pedido", "Un camión por pedido", "Referencia", un_camion_por_pedido),
    Algoritmo("vecino_mas_cercano", "Vecino más cercano", "Heurística clásica", vecino_mas_cercano),
    Algoritmo("clarke_wright", "Clarke-Wright (ahorros)", "Heurística clásica", clarke_wright),
    Algoritmo("barrido", "Barrido (sweep)", "Heurística clásica", barrido),
    Algoritmo("ortools_cheapest_arc", "OR-Tools: arco más barato", "OR-Tools, primera solución",
              lambda p, t: _ortools(p, t, _FS.PATH_CHEAPEST_ARC)),
    Algoritmo("ortools_savings", "OR-Tools: ahorros", "OR-Tools, primera solución",
              lambda p, t: _ortools(p, t, _FS.SAVINGS)),
    Algoritmo("ortools_insercion", "OR-Tools: inserción en paralelo", "OR-Tools, primera solución",
              lambda p, t: _ortools(p, t, _FS.PARALLEL_CHEAPEST_INSERTION)),
    Algoritmo("ortools_gls", "OR-Tools + Guided Local Search", "OR-Tools + metaheurística",
              lambda p, t: _ortools(p, t, _FS.PATH_CHEAPEST_ARC, _LS.GUIDED_LOCAL_SEARCH)),
    Algoritmo("ortools_recocido", "OR-Tools + recocido simulado", "OR-Tools + metaheurística",
              lambda p, t: _ortools(p, t, _FS.PATH_CHEAPEST_ARC, _LS.SIMULATED_ANNEALING)),
    Algoritmo("ortools_tabu", "OR-Tools + búsqueda tabú", "OR-Tools + metaheurística",
              lambda p, t: _ortools(p, t, _FS.PATH_CHEAPEST_ARC, _LS.TABU_SEARCH)),
    Algoritmo("ortools_cpsat", "OR-Tools + GLS + CP-SAT (el nuestro)", "El nuestro", ortools_cpsat),
)


# --- Medir --------------------------------------------------------------------------------------

def evaluar(problema: _Problema, km: np.ndarray, recorridos: Recorridos) -> dict:
    """Cifras del plan y si es válido: todos los pedidos una vez, capacidad y caducidad."""
    visitados = sorted(n for r in recorridos for n in r)
    valido = visitados == list(range(1, problema.num_pedidos + 1)) and all(_cabe(problema, r) for r in recorridos)
    total_km = sum(km[a, b] for r in recorridos
                   for a, b in zip([INDICE_DEPOSITO, *r], [*r, INDICE_DEPOSITO], strict=False))
    return {"Camiones": len(recorridos), "Km": round(float(total_km)),
            "Coste": round(float(total_km) * COSTE_KM), "Valido": valido}


def comparar(pedidos: pd.DataFrame, matriz_km: pd.DataFrame | None = None,
             capacidad: int = CAPACIDAD_POR_DEFECTO, tiempo_s: int = TIEMPO_S,
             algoritmos: tuple[Algoritmo, ...] = ALGORITMOS) -> pd.DataFrame:
    """Una fila por algoritmo con sus camiones, km, coste, tiempo y si el plan es válido."""
    problema, km = problema_de(pedidos, matriz_km, capacidad)
    angulos = np.arctan2(pedidos["Latitud"].to_numpy() - MATARO_LAT,
                         pedidos["Longitud"].to_numpy() - MATARO_LON)
    filas = []
    for alg in algoritmos:
        inicio = time.perf_counter()
        if alg.clave == "barrido":
            recorridos = barrido(problema, tiempo_s, angulos)
        else:
            recorridos = alg.funcion(problema, tiempo_s)
        segundos = time.perf_counter() - inicio
        filas.append({"Algoritmo": alg.nombre, "Clave": alg.clave, "Familia": alg.familia,
                      **evaluar(problema, km, recorridos), "Segundos": round(segundos, 2),
                      "MinimoCapacidad": math.ceil(sum(problema.unidades) / capacidad)})
    return pd.DataFrame(filas)


def escenarios(splits: tuple[str, ...] = ("val", "test"), por_split: int | None = None):
    """(split, número, pedidos) de los escenarios del generador de Javier."""
    tablas = load_tables()
    vistos = {s: 0 for s in splits}
    for split, idx, esc in iterar_escenarios(tablas):
        if split in splits and (por_split is None or vistos[split] < por_split):
            vistos[split] += 1
            yield split, idx, build_orders({**tablas, **esc})


def ejecutar(por_split: int | None = None, tiempo_s: int = TIEMPO_S) -> pd.DataFrame:
    """Compara en validación, prueba y los pedidos reales. Va guardando el CSV por si se corta."""
    partes = []
    reales = leer_gold(TablaGold.PEDIDOS)
    for split, idx, pedidos in [*escenarios(por_split=por_split), ("real", 0, reales)]:
        matriz = leer_matriz_carretera() if split == "real" else None  # escenarios: línea recta
        r = comparar(pedidos, matriz, tiempo_s=tiempo_s).assign(Conjunto=split, Escenario=idx,
                                                              Pedidos=len(pedidos))
        partes.append(r)
        pd.concat(partes).to_csv(CSV_RESULTADOS, index=False)
        camiones = ", ".join(f"{c}={n}" for c, n in zip(r["Clave"], r["Camiones"], strict=True))
        print(f"{split} {idx}: {camiones}", flush=True)
    return pd.concat(partes, ignore_index=True)


# --- Resumen y gráficos -------------------------------------------------------------------------

def resumen(resultados: pd.DataFrame, conjunto: str) -> pd.DataFrame:
    """Métricas por algoritmo en un conjunto, con las ideas de la clase de métricas (P3):

    No hay un óptimo conocido, así que la referencia de cada escenario es el mejor plan válido que
    ha encontrado cualquier algoritmo: la flota más pequeña y, con esa flota, los menos km.
    - Válido (%): planes que cumplen capacidad, caducidad y sirven todos los pedidos. Todos sacan
      el 100 %: como en la paradoja de la accuracy, esta métrica sola no distingue nada.
    - Acierto (%): escenarios en los que saca la flota más pequeña (la accuracy de «acierta o no»).
    - MAE y RMSE de camiones: cuántos camiones de más saca respecto a la referencia (regresión).
      El RMSE castiga más los fallos grandes: un día malo pesa más que muchos casi buenos.
    - Exceso de km (%): km de más respecto a la referencia, en relativo (como el MAPE).
    """
    r = resultados[resultados["Conjunto"] == conjunto].copy()
    validos = r[r["Valido"]]
    flota_ref = validos.groupby("Escenario")["Camiones"].min()
    km_ref = (validos[validos["Camiones"] == validos["Escenario"].map(flota_ref)]
              .groupby("Escenario")["Km"].min())
    r["Acierto"] = r["Valido"] & (r["Camiones"] == r["Escenario"].map(flota_ref))
    r["ErrorCamiones"] = r["Camiones"] - r["Escenario"].map(flota_ref)
    r["ExcesoKm"] = 100 * (r["Km"] / r["Escenario"].map(km_ref) - 1)
    tabla = r.groupby(["Algoritmo", "Familia"], sort=False).agg(
        Escenarios=("Escenario", "nunique"),
        ValidoPct=("Valido", lambda v: 100 * v.mean()),
        AciertoPct=("Acierto", lambda v: 100 * v.mean()),
        MAECamiones=("ErrorCamiones", lambda e: e.abs().mean()),
        RMSECamiones=("ErrorCamiones", lambda e: float(np.sqrt((e ** 2).mean()))),
        ExcesoKmPct=("ExcesoKm", "mean"),
        Camiones=("Camiones", "mean"), Km=("Km", "mean"), Coste=("Coste", "mean"),
        Segundos=("Segundos", "mean"), MinimoCapacidad=("MinimoCapacidad", "mean"),
    ).reset_index()
    return tabla.sort_values(["AciertoPct", "MAECamiones", "ExcesoKmPct"], ascending=[False, True, True])


COLOR_FAMILIA = {
    "Referencia": "#b8b8b5",
    "Heurística clásica": "#e0a458",
    "OR-Tools, primera solución": "#7fb0e8",
    "OR-Tools + metaheurística": "#2a78d6",
    "El nuestro": "#0E7C86",
}


def _estilo() -> None:
    """Estilo común de los gráficos de la comparativa."""
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "axes.titlelocation": "left", "figure.dpi": 130})


def graficos(resultados: pd.DataFrame, carpeta: Path = CARPETA) -> list[Path]:
    """Tres gráficos para la documentación (sin la referencia de 500 camiones, que lo aplastaría)."""
    carpeta.mkdir(parents=True, exist_ok=True)
    _estilo()
    sin_ref = lambda t: t[t["Familia"] != "Referencia"]  # noqa: E731
    val, test = sin_ref(resumen(resultados, "val")), sin_ref(resumen(resultados, "test"))
    rutas = []

    # 1. Camiones de media en validación
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    orden = val.sort_values("Camiones", ascending=False)
    ax.barh(orden["Algoritmo"], orden["Camiones"], color=[COLOR_FAMILIA[f] for f in orden["Familia"]], height=0.6)
    minimo = val["MinimoCapacidad"].iloc[0]
    ax.axvline(minimo, color="#52514e", ls="--", lw=1)
    ax.text(minimo + 0.3, len(orden) - 0.4, f"mínimo solo por capacidad ({minimo:.0f})", fontsize=8.5, color="#52514e")
    for y, v in enumerate(orden["Camiones"]):
        ax.text(v + 0.3, y, f"{v:.1f}".replace(".", ","), va="center", fontsize=8.5)
    ax.set_xlim(minimo - 8, orden["Camiones"].max() + 6)
    ax.set_xlabel("Camiones de media (15 escenarios de validación, 500 pedidos)")
    ax.set_title("Cuántos camiones necesita cada algoritmo")
    ax.grid(axis="x", color="#e6e5e1")
    ax.set_axisbelow(True)
    rutas.append(carpeta / "comp_01_camiones.png")
    fig.tight_layout()
    fig.savefig(rutas[-1], bbox_inches="tight")
    plt.close(fig)

    # 2. % de acierto (saca la flota más pequeña) en validación y en prueba
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    orden = val.sort_values("AciertoPct")
    prueba = test.set_index("Algoritmo").loc[orden["Algoritmo"], "AciertoPct"].to_numpy()
    y = np.arange(len(orden))
    ax.barh(y + 0.19, orden["AciertoPct"], height=0.36, color="#2a78d6", label="Validación (para elegir)")
    ax.barh(y - 0.19, prueba, height=0.36, color="#0E7C86", label="Prueba (para confirmar)")
    for yy, v, t in zip(y, orden["AciertoPct"], prueba, strict=False):
        ax.text(v + 1, yy + 0.19, f"{v:.0f} %", va="center", fontsize=8)
        ax.text(t + 1, yy - 0.19, f"{t:.0f} %", va="center", fontsize=8)
    ax.set_yticks(y, orden["Algoritmo"])
    ax.set_xlim(0, 110)
    ax.set_xlabel("% de escenarios en los que saca la flota más pequeña")
    ax.set_title("Acierto de cada algoritmo")
    ax.legend(fontsize=8.5, frameon=False, loc="lower right")
    ax.grid(axis="x", color="#e6e5e1")
    ax.set_axisbelow(True)
    rutas.append(carpeta / "comp_02_acierto.png")
    fig.tight_layout()
    fig.savefig(rutas[-1], bbox_inches="tight")
    plt.close(fig)

    # 3. Calidad frente a tiempo, una etiqueta por grupo para que no se pisen
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    for f, g in val.groupby("Familia", sort=False):
        ax.scatter(g["Segundos"], g["Camiones"], s=70, color=COLOR_FAMILIA[f], label=f,
                   edgecolor="white", linewidth=1, zorder=3)
    grupos = {
        "Barrido": ["Barrido (sweep)"], "Clarke-Wright": ["Clarke-Wright (ahorros)"],
        "Vecino más cercano": ["Vecino más cercano"],
        "OR-Tools, primera solución (3)": list(val.loc[val["Familia"] == "OR-Tools, primera solución", "Algoritmo"]),
        "GLS, tabú y recocido": list(val.loc[val["Familia"] == "OR-Tools + metaheurística", "Algoritmo"]),
        "El nuestro (GLS + CP-SAT)": list(val.loc[val["Familia"] == "El nuestro", "Algoritmo"]),
    }
    for texto, nombres in grupos.items():
        g = val[val["Algoritmo"].isin(nombres)]
        ax.annotate(texto, (g["Segundos"].mean(), g["Camiones"].mean()), xytext=(8, 6),
                    textcoords="offset points", fontsize=8, color="#52514e")
    ax.set_xscale("symlog", linthresh=1)
    ax.set_xlabel("Segundos de cálculo de media (escala logarítmica)")
    ax.set_ylabel("Camiones de media")
    ax.set_title("Calidad frente a tiempo de cálculo (validación)")
    ax.legend(fontsize=8, frameon=False, loc="upper right")
    ax.grid(color="#e6e5e1")
    ax.set_axisbelow(True)
    rutas.append(carpeta / "comp_03_tiempo.png")
    fig.tight_layout()
    fig.savefig(rutas[-1], bbox_inches="tight")
    plt.close(fig)
    return rutas


def main(argv: list[str]) -> None:
    """Ejecuta la comparativa, enseña el resumen de cada conjunto y guarda los gráficos."""
    por_split = int(argv[0]) if argv else None
    resultados = ejecutar(por_split)
    for conjunto in ("val", "test", "real"):
        print(f"\n== {conjunto}\n" + resumen(resultados, conjunto).to_string(index=False))
    graficos(resultados)


if __name__ == "__main__":
    main(sys.argv[1:])
