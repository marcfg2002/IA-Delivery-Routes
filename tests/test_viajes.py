"""Pruebas del reparto de viajes entre camiones (varios viajes por camión)."""
import pytest

from ia_delivery.viajes import Viaje, asignar_viajes, horas_reales

TIEMPO_TEST_S = 1


def _camiones(asignaciones):
    return len({a.camion for a in asignaciones})


# --- Horas reales con los descansos del tacógrafo -------------------------------------

@pytest.mark.parametrize(
    ("conduccion", "reales"),
    [
        (0, 0),
        (5, 5),      # cabe en una jornada: sin descanso
        (9, 9),      # una jornada justa
        (10, 25),    # 9 h, 15 h de descanso y 1 h más
        (18, 33),    # dos jornadas: un descanso
        (18.5, 48.5),  # tres jornadas: dos descansos
    ],
)
def test_horas_reales_suma_los_descansos(conduccion, reales):
    assert horas_reales(conduccion, horas_conduccion_dia=9) == pytest.approx(reales)


# --- Reparto de viajes -----------------------------------------------------------------

def test_sin_viajes_no_hay_camiones():
    assert asignar_viajes([], TIEMPO_TEST_S) == []


def test_si_da_tiempo_un_camion_hace_los_dos_viajes():
    viajes = [Viaje(listo_h=0, ultima_salida_h=0, duracion_h=10), Viaje(listo_h=0, ultima_salida_h=20, duracion_h=5)]

    asignaciones = asignar_viajes(viajes, TIEMPO_TEST_S)

    assert _camiones(asignaciones) == 1
    assert asignaciones[0].salida_h == 0
    assert asignaciones[1].salida_h >= 10  # sale cuando ha vuelto el camión


def test_si_no_da_tiempo_hacen_falta_dos_camiones():
    viajes = [Viaje(listo_h=0, ultima_salida_h=0, duracion_h=10), Viaje(listo_h=0, ultima_salida_h=5, duracion_h=5)]

    assert _camiones(asignar_viajes(viajes, TIEMPO_TEST_S)) == 2


def test_sin_espera_todos_los_viajes_salen_a_su_hora():
    # Listos a las 0, 5 y 12 h, sin poder esperar: el camión del primero vuelve a las 10 y hace el de las 12
    viajes = [
        Viaje(listo_h=0, ultima_salida_h=0, duracion_h=10),
        Viaje(listo_h=5, ultima_salida_h=5, duracion_h=4),
        Viaje(listo_h=12, ultima_salida_h=12, duracion_h=4),
    ]

    asignaciones = asignar_viajes(viajes, TIEMPO_TEST_S)

    assert [a.salida_h for a in asignaciones] == [0, 5, 12]
    assert _camiones(asignaciones) == 2


def test_un_mismo_camion_nunca_tiene_dos_viajes_a_la_vez():
    viajes = [Viaje(listo_h=0, ultima_salida_h=30, duracion_h=d) for d in (6, 7, 8, 9, 10)]

    asignaciones = asignar_viajes(viajes, TIEMPO_TEST_S)

    for camion in {a.camion for a in asignaciones}:
        tramos = sorted((a.salida_h, a.salida_h + v.duracion_h)
                        for a, v in zip(asignaciones, viajes, strict=True) if a.camion == camion)
        assert all(fin <= inicio for (_, fin), (inicio, _) in zip(tramos, tramos[1:], strict=False))
    assert all(v.listo_h <= a.salida_h <= v.ultima_salida_h for a, v in zip(asignaciones, viajes, strict=False))
