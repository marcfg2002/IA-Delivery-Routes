"""
Análisis de rendimiento del optimizador (Goal 6).

Mide cuánto tarda el optimizador y qué planes da según el número de pedidos y el tiempo de
búsqueda, y comprueba el RNF-1 (500 pedidos en menos de 2 minutos). Se mide hasta 5.000 pedidos, el volumen
de los scripts de los profes.

Los escenarios se sacan de los 133 pedidos reales con una semilla fija: con menos pedidos, una
muestra; con más, se repiten pedidos (cada uno con su propio IdPedido). Cuando estén los
escenarios de Javier, se le pueden pasar a `analizar` en su lugar.

Uso (desde la raíz del proyecto, con PYTHONPATH=src):
    python -m ia_delivery.rendimiento
escribe docs/rendimiento/rendimiento.csv y los gráficos de docs/img/rendimiento/.
"""
from __future__ import annotations

import math
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # sin ventana: solo se guardan los PNG
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from ia_delivery.bbdd_grande import PEDIDOS_GRANDE  # noqa: E402
from ia_delivery.data import ROOT  # noqa: E402
from ia_delivery.gold import TablaGold, leer_gold, leer_matriz_carretera  # noqa: E402
from ia_delivery.optimizador import CAPACIDAD_POR_DEFECTO, resolver  # noqa: E402

TAMANOS = (50, 133, 250, 500, 1000, 2000, 5000)
TIEMPOS_S = (1, 5, 10)
SEMILLA = 2026
LIMITE_RNF1_S = 120  # RNF-1: menos de 2 minutos

CSV = ROOT / "docs" / "rendimiento" / "rendimiento.csv"
CSV_BBDD_GRANDE = ROOT / "docs" / "rendimiento" / "rendimiento_bbdd_grande.csv"
CARPETA_GRAFICOS = ROOT / "docs" / "img" / "rendimiento"
COLUMNAS = ("Pedidos", "TiempoBusquedaS", "Segundos", "Camiones", "MinimoCapacidad", "Km", "SinServir", "CumpleRNF1")


def escenario(pedidos: pd.DataFrame, num_pedidos: int, semilla: int = SEMILLA) -> pd.DataFrame:
    """`num_pedidos` pedidos sacados de los reales (con repetición si hacen falta más) y con IdPedido 1..n."""
    muestra = pedidos.sample(num_pedidos, replace=num_pedidos > len(pedidos), random_state=semilla)
    return muestra.reset_index(drop=True).assign(IdPedido=range(1, num_pedidos + 1))


def medir(pedidos: pd.DataFrame, tiempo_s: int, capacidad: int, matriz_km: pd.DataFrame | None) -> dict:
    """Una ejecución del optimizador: cuánto tarda y qué plan da."""
    inicio = time.perf_counter()
    plan = resolver(pedidos, capacidad, tiempo_s=tiempo_s, matriz_km=matriz_km)
    segundos = time.perf_counter() - inicio
    return {
        "Pedidos": len(pedidos),
        "TiempoBusquedaS": tiempo_s,
        "Segundos": round(segundos, 1),
        "Camiones": plan.num_camiones,
        "MinimoCapacidad": math.ceil(pedidos["Unidades"].sum() / capacidad),
        "Km": round(plan.km_totales),
        "SinServir": len(plan.pedidos_sin_servir),
        # Cumple si tarda menos de 2 minutos y no se deja pedidos (antes, con 2.000, no servía ninguno)
        "CumpleRNF1": segundos < LIMITE_RNF1_S and not plan.pedidos_sin_servir,
    }


def analizar(
    pedidos: pd.DataFrame,
    tamanos: tuple[int, ...] = TAMANOS,
    tiempos_s: tuple[int, ...] = TIEMPOS_S,
    capacidad: int = CAPACIDAD_POR_DEFECTO,
    matriz_km: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Una fila por cada combinación de número de pedidos y tiempo de búsqueda."""
    filas = [medir(escenario(pedidos, n), t, capacidad, matriz_km) for n in tamanos for t in tiempos_s]
    return pd.DataFrame(filas, columns=list(COLUMNAS))


def _eje_pedidos(eje, resultados: pd.DataFrame) -> None:
    """Eje de pedidos en escala logarítmica, con una marca en cada tamaño medido (de 50 a 5.000)."""
    eje.set_xscale("log")
    tamanos = sorted(resultados["Pedidos"].unique())
    eje.set_xticks(tamanos, [f"{n:,}".replace(",", ".") for n in tamanos])
    eje.minorticks_off()


def graficos(resultados: pd.DataFrame, carpeta: str | Path = CARPETA_GRAFICOS) -> list[Path]:
    """Dos gráficos: el tiempo de cálculo y los camiones frente al número de pedidos."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    rutas = [carpeta / "ren_01_tiempo.png", carpeta / "ren_02_camiones.png"]

    figura, eje = plt.subplots(figsize=(8, 4.5))
    for tiempo_s, grupo in resultados.groupby("TiempoBusquedaS"):
        eje.plot(grupo["Pedidos"], grupo["Segundos"], marker="o", label=f"{tiempo_s} s por búsqueda")
    eje.axhline(LIMITE_RNF1_S, color="#C0392B", linestyle="--", label="Límite del RNF-1 (2 min)")
    eje.set(xlabel="Pedidos (escala logarítmica)", ylabel="Segundos de cálculo",
            title="Tiempo de cálculo del optimizador")
    _eje_pedidos(eje, resultados)
    eje.legend()
    eje.grid(alpha=0.3)
    figura.tight_layout()
    figura.savefig(rutas[0], dpi=150)
    plt.close(figura)

    figura, eje = plt.subplots(figsize=(8, 4.5))
    for tiempo_s, grupo in resultados.groupby("TiempoBusquedaS"):
        eje.plot(grupo["Pedidos"], grupo["Camiones"], marker="o", label=f"{tiempo_s} s por búsqueda")
    minimos = resultados.drop_duplicates("Pedidos")
    eje.plot(minimos["Pedidos"], minimos["MinimoCapacidad"], color="black", linestyle=":",
             label="Mínimo solo por capacidad")
    eje.set(xlabel="Pedidos (escala logarítmica)", ylabel="Camiones",
            title="Camiones del plan frente al mínimo por capacidad")
    eje.set_yscale("log")
    _eje_pedidos(eje, resultados)
    eje.legend()
    eje.grid(alpha=0.3)
    figura.tight_layout()
    figura.savefig(rutas[1], dpi=150)
    plt.close(figura)
    return rutas


def main() -> None:
    """Ejecuta el análisis de rendimiento y guarda la tabla y los gráficos."""
    resultados = analizar(leer_gold(TablaGold.PEDIDOS), matriz_km=leer_matriz_carretera())
    CSV.parent.mkdir(parents=True, exist_ok=True)
    resultados.to_csv(CSV, index=False)
    print(resultados.to_string(index=False))
    # La BBDD grande (5.000 pedidos de 200 líneas, 1.500 destinos, en línea recta)
    grande = pd.DataFrame([medir(pd.read_parquet(PEDIDOS_GRANDE), t, CAPACIDAD_POR_DEFECTO, None)
                           for t in TIEMPOS_S], columns=list(COLUMNAS))
    grande.to_csv(CSV_BBDD_GRANDE, index=False)
    print(grande.to_string(index=False))
    for ruta in [CSV, CSV_BBDD_GRANDE, *graficos(resultados)]:
        print(f"Escrito {ruta.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
