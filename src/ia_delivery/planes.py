"""
Planes ya calculados para los valores por defecto del simulador.

Render (plan gratis) tiene muy poca CPU: el optimizador se queda sin tiempo (110 s como mucho,
RNF-1) antes de que CP-SAT quite el último camión, y sale 45 camiones en vez de 44. Para que la web
enseñe lo mismo que en local, calculamos aquí el plan de los valores por defecto (capacidad,
velocidad y coste de la barra lateral) para cada espera máxima, y lo guardamos en la capa Gold.
El simulador usa estos planes si los valores coinciden; con otros valores calcula en directo.

No forma parte de `construir_gold` porque OR-Tools corta por tiempo y el resultado puede cambiar
un poco de una máquina a otra (por eso el test de «Gold al día» no lo comprueba).

Ejecución (desde la raíz del proyecto, con PYTHONPATH=src):
    python -m ia_delivery.planes [segundos por búsqueda]
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import pandas as pd

from ia_delivery.gold import GOLD_DIR, TablaGold, leer_gold, leer_matriz_carretera
from ia_delivery.optimizador import (
    CAPACIDAD_POR_DEFECTO,
    COSTE_KM,
    VELOCIDAD_KMH,
    PlanRutas,
    Ruta,
    TipoDistancia,
    resolver,
)

ARCHIVO_PLANES = "planes.parquet"
ESPERAS_H = (0, 12, 24, 48)  # las opciones de la barra lateral
TIEMPO_PLANES_S = 10  # como en local; con más, el plazo total (110 s) corta antes la reducción de camiones

Clave = tuple[int, float, float, float]  # capacidad, velocidad, coste por km, espera


def clave(capacidad: float, velocidad: float, coste_km: float, espera: float) -> Clave:
    """Misma clave aunque el número venga como 1.2 o 1.2000000001 desde la barra lateral."""
    return int(capacidad), round(float(velocidad), 2), round(float(coste_km), 2), round(float(espera), 2)


def _texto(valores) -> str:
    """Lista de valores como texto separado por comas, para guardarla en Parquet."""
    return ",".join(str(v) for v in valores)


def _numeros(texto: str, tipo=float) -> tuple:
    """Lo contrario de _texto: «1,2,3» → (1, 2, 3)."""
    return tuple(tipo(v) for v in texto.split(",")) if texto else ()


def plan_a_tabla(plan: PlanRutas, k: Clave) -> pd.DataFrame:
    """Una fila por viaje, con los valores del simulador que dan este plan."""
    capacidad, velocidad, coste_km, espera = k
    filas = [{
        "Capacidad": capacidad, "Velocidad": velocidad, "CosteKm": coste_km, "Espera": espera,
        "Camion": r.camion, "Viaje": r.viaje, "SalidaH": r.salida_h,
        "Paradas": _texto(r.paradas), "HorasLlegada": _texto(r.horas_llegada),
        "Km": r.km, "Unidades": r.unidades, "Horas": r.horas, "Coste": r.coste,
        "SinServir": _texto(plan.pedidos_sin_servir),
        "Distancias": plan.distancias.name if plan.distancias else "",
    } for r in plan.rutas]
    return pd.DataFrame(filas)


def tabla_a_planes(tabla: pd.DataFrame) -> dict[Clave, PlanRutas]:
    """Lo contrario de `plan_a_tabla`, para todos los planes de la tabla."""
    planes = {}
    for k, grupo in tabla.groupby(["Capacidad", "Velocidad", "CosteKm", "Espera"], sort=False):
        rutas = tuple(Ruta(
            camion=int(f.Camion), paradas=_numeros(f.Paradas, int), horas_llegada=_numeros(f.HorasLlegada),
            km=float(f.Km), unidades=int(f.Unidades), horas=float(f.Horas), coste=float(f.Coste),
            viaje=int(f.Viaje), salida_h=float(f.SalidaH),
        ) for f in grupo.itertuples())
        primera = grupo.iloc[0]
        distancias = TipoDistancia[primera["Distancias"]] if primera["Distancias"] else None
        planes[clave(*k)] = PlanRutas(rutas, _numeros(primera["SinServir"], int), distancias)
    return planes


def con_coste(plan: PlanRutas, coste_km: float) -> PlanRutas:
    """El mismo plan con otro coste por km (las rutas no dependen del coste)."""
    return replace(plan, rutas=tuple(replace(r, coste=r.km * coste_km) for r in plan.rutas))


def leer_planes(gold_dir: str | Path = GOLD_DIR) -> dict[Clave, PlanRutas]:
    """Planes guardados, o ninguno si todavía no se han calculado."""
    ruta = Path(gold_dir) / ARCHIVO_PLANES
    return tabla_a_planes(pd.read_parquet(ruta)) if ruta.exists() else {}


def calcular_planes(tiempo_s: int = TIEMPO_PLANES_S) -> pd.DataFrame:
    """Plan de los valores por defecto para cada espera máxima, en una sola tabla."""
    pedidos, km = leer_gold(TablaGold.PEDIDOS), leer_matriz_carretera()
    tablas = []
    for espera in ESPERAS_H:
        k = clave(CAPACIDAD_POR_DEFECTO, VELOCIDAD_KMH, COSTE_KM, espera)
        plan = resolver(pedidos, CAPACIDAD_POR_DEFECTO, velocidad_kmh=VELOCIDAD_KMH, coste_km=COSTE_KM,
                        tiempo_s=tiempo_s, espera_max_horas=espera, matriz_km=km)
        print(f"Espera {espera} h: {plan.num_camiones} camiones, {plan.num_viajes} viajes, "
              f"{plan.km_totales:,.0f} km", flush=True)
        tablas.append(plan_a_tabla(plan, k))
    return pd.concat(tablas, ignore_index=True)


def main(argv: list[str]) -> None:
    """Calcula los planes y los guarda en data/gold/planes.parquet."""
    tiempo_s = int(argv[0]) if argv else TIEMPO_PLANES_S
    ruta = GOLD_DIR / ARCHIVO_PLANES
    calcular_planes(tiempo_s).to_parquet(ruta, index=False)
    print(f"Escrito {ruta}")


if __name__ == "__main__":
    main(sys.argv[1:])
