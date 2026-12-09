"""
Varios viajes por camión (decisión del apartado 1.5 de la documentación).

El optimizador hace rutas, y cada ruta es un viaje que sale de Mataró y vuelve. Aquí se reparten
esos viajes entre camiones: un camión que ya ha vuelto puede hacer otro viaje si da tiempo.

- Un viaje puede salir cuando sus pedidos están listos y, como mucho, en su «última salida»: la
  hora más tardía a la que todas sus entregas siguen llegando antes de caducar y a la que sus
  pedidos no han esperado en Mataró más de lo permitido.
- Mientras dura el viaje (conducción con los descansos del tacógrafo, más la carga del siguiente
  en Mataró), el camión no puede hacer otro.

Se busca el menor número de camiones: primero con un reparto voraz y, si hay viajes que se pueden
encadenar, con CP-SAT (el solver exacto de OR-Tools) partiendo del voraz.
Los tiempos van en horas reales desde que está listo el primer pedido.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from ortools.sat.python import cp_model

HORAS_POR_DIA = 24
MINUTOS_POR_HORA = 60  # CP-SAT solo trabaja con enteros: los tiempos van en minutos
MAX_VIAJES_CP_SAT = 300  # con más viajes, el reparto voraz (el modelo de CP-SAT crece con viajes × camiones)


@dataclass(frozen=True)
class Viaje:
    """Lo que hace falta saber de una ruta para encadenarla con otras en el mismo camión."""

    listo_h: float          # cuándo puede salir: sus pedidos están listos
    ultima_salida_h: float  # lo más tarde que puede salir
    duracion_h: float       # cuánto tiempo ocupa el camión (ida, vuelta, descansos y carga)


@dataclass(frozen=True)
class Asignacion:
    """Viaje asignado: qué camión lo hace y a qué hora sale de Mataró."""
    camion: int      # 0, 1, 2…
    salida_h: float


def horas_reales(horas_conduccion: float, horas_conduccion_dia: float) -> float:
    """Horas de reloj para conducir `horas_conduccion`: tras cada jornada al volante se descansa el
    resto del día. Con 9 h al día, 10 h de conducción son 9 h + 15 h de descanso + 1 h = 25 h."""
    if horas_conduccion <= 0:
        return 0.0
    jornadas = math.ceil(horas_conduccion / horas_conduccion_dia)
    return horas_conduccion + (jornadas - 1) * (HORAS_POR_DIA - horas_conduccion_dia)


def asignar_viajes(viajes: Sequence[Viaje], tiempo_s: int) -> list[Asignacion]:
    """Camión y hora de salida de cada viaje (en el mismo orden), con los menos camiones posibles."""
    if not viajes:
        return []
    voraz = _asignacion_voraz(viajes)
    if len(viajes) > MAX_VIAJES_CP_SAT:
        # CP-SAT necesita una variable por viaje y camión: con miles de viajes (la BBDD grande),
        # solo montar el modelo ya no cabe en el tiempo del RNF-1. Se queda el reparto voraz.
        return voraz
    if not _alguno_encadenable(viajes):
        return voraz  # ningún camión vuelve a tiempo para otro viaje: uno por viaje
    exacta = _asignacion_cp_sat(viajes, voraz, tiempo_s)
    if exacta is not None and _num_camiones(exacta) < _num_camiones(voraz):
        return exacta
    return voraz


def _num_camiones(asignaciones: Sequence[Asignacion]) -> int:
    """Camiones distintos de las asignaciones."""
    return len({a.camion for a in asignaciones})


def _alguno_encadenable(viajes: Sequence[Viaje]) -> bool:
    """¿Hay algún viaje que pueda salir después de que vuelva el camión de otro?"""
    return any(
        a.listo_h + a.duracion_h <= b.ultima_salida_h
        for i, a in enumerate(viajes) for j, b in enumerate(viajes) if i != j
    )


def _asignacion_voraz(viajes: Sequence[Viaje]) -> list[Asignacion]:
    """Por orden de última salida, cada viaje va al camión que, quedando libre a tiempo, queda más
    ajustado; si ninguno llega, sale un camión nuevo."""
    libre_desde: list[float] = []
    asignaciones: dict[int, Asignacion] = {}
    for j in sorted(range(len(viajes)), key=lambda j: (viajes[j].ultima_salida_h, viajes[j].listo_h)):
        viaje = viajes[j]
        a_tiempo = [c for c, hora in enumerate(libre_desde) if hora <= viaje.ultima_salida_h]
        camion = max(a_tiempo, key=libre_desde.__getitem__) if a_tiempo else len(libre_desde)
        if camion == len(libre_desde):
            libre_desde.append(0.0)
        salida = max(viaje.listo_h, libre_desde[camion])
        libre_desde[camion] = salida + viaje.duracion_h
        asignaciones[j] = Asignacion(camion=camion, salida_h=salida)
    return [asignaciones[j] for j in range(len(viajes))]


def _asignacion_cp_sat(
    viajes: Sequence[Viaje], voraz: Sequence[Asignacion], tiempo_s: int,
) -> list[Asignacion] | None:
    """Reparto con CP-SAT: como mucho tantos camiones como el voraz, que se le da como pista."""
    num_camiones = _num_camiones(voraz)
    modelo = cp_model.CpModel()
    usado = [modelo.NewBoolVar(f"camion{c}") for c in range(num_camiones)]
    for c in range(num_camiones - 1):
        modelo.Add(usado[c] >= usado[c + 1])  # los camiones son iguales: se usan en orden
    salidas, en_camion = [], []
    tramos: list[list] = [[] for _ in range(num_camiones)]
    for j, viaje in enumerate(viajes):
        desde = round(viaje.listo_h * MINUTOS_POR_HORA)
        hasta = max(desde, math.floor(viaje.ultima_salida_h * MINUTOS_POR_HORA))
        salida = modelo.NewIntVar(desde, hasta, f"salida{j}")
        duracion = math.ceil(viaje.duracion_h * MINUTOS_POR_HORA)
        en = [modelo.NewBoolVar(f"viaje{j}_camion{c}") for c in range(num_camiones)]
        modelo.AddExactlyOne(en)
        for c in range(num_camiones):
            modelo.AddImplication(en[c], usado[c])
            tramos[c].append(modelo.NewOptionalFixedSizeIntervalVar(salida, duracion, en[c], f"tramo{j}_{c}"))
        modelo.AddHint(salida, min(hasta, max(desde, round(voraz[j].salida_h * MINUTOS_POR_HORA))))
        modelo.AddHint(en[voraz[j].camion], 1)
        salidas.append(salida)
        en_camion.append(en)
    for tramos_camion in tramos:
        modelo.AddNoOverlap(tramos_camion)
    modelo.Minimize(sum(usado))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = tiempo_s
    if solver.Solve(modelo) not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    return [
        Asignacion(
            camion=next(c for c in range(num_camiones) if solver.Value(en[c])),
            salida_h=min(viaje.ultima_salida_h, max(viaje.listo_h, solver.Value(salida) / MINUTOS_POR_HORA)),
        )
        for viaje, salida, en in zip(viajes, salidas, en_camion, strict=False)
    ]
