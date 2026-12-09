"""Pruebas de las animaciones del simulador (issue #10)."""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from animaciones import (  # noqa: E402
    CLASES_CAMBIO,
    CSS_ANIMACIONES,
    DURACION_APARECER_S,
    DURACION_CIFRA_S,
    DURACION_RUTA_S,
    FIN_ENTRADA_S,
    INICIO_GIRO_S,
    INICIO_RUTA_S,
    NUM_PARADAS,
    cifra_animada,
    css_mapa,
    estado_animacion,
    grupos_de_miles,
    llegada_s,
)

# Lo único que se anima: transform y opacity (fluido) y los contadores de las cifras
PROPIEDADES_ANIMABLES = {"transform", "opacity", "--n0", "--n1", "--n2"}
DURACION_MAXIMA_ENTRADA_S = 2.0


def _propiedades_de_keyframes(css: str) -> set[str]:
    bloques = re.findall(r"@keyframes\s+[\w-]+\s*\{((?:[^{}]*\{[^{}]*\})*)[^{}]*\}", css)
    assert bloques, "no hay @keyframes"
    return {prop for bloque in bloques for prop in re.findall(r"([\w-]+)\s*:", bloque)}


@pytest.mark.parametrize("valor, grupos", [(41, [41]), (0, [0]), (819617, [819, 617]), (1000000, [1, 0, 0])])
def test_grupos_de_miles(valor, grupos):
    assert grupos_de_miles(valor) == grupos


def test_cifra_animada_guarda_el_texto_real():
    html = cifra_animada(819617)
    assert '<span class="sr">819.617</span>' in html
    assert 'class="cifra g2"' in html
    assert "--g0:819;--g1:617" in html
    assert 'aria-hidden="true"' in html


@pytest.mark.parametrize("valor", [-1, 1_000_000_000])
def test_cifra_animada_fuera_de_rango(valor):
    with pytest.raises(ValueError):
        cifra_animada(valor)


def test_el_camion_llega_a_cada_parada_en_orden():
    llegadas = [llegada_s(i) for i in range(NUM_PARADAS)]
    assert llegadas[0] == pytest.approx(INICIO_RUTA_S)
    assert llegadas[-1] == pytest.approx(INICIO_RUTA_S + DURACION_RUTA_S)
    assert llegadas == sorted(llegadas)


def test_la_entrada_dura_menos_de_dos_segundos():
    assert llegada_s(NUM_PARADAS - 1) + DURACION_CIFRA_S < DURACION_MAXIMA_ENTRADA_S
    assert FIN_ENTRADA_S < DURACION_MAXIMA_ENTRADA_S


def test_la_carretera_gira_cuando_ya_han_aparecido_todas_las_paradas():
    assert INICIO_GIRO_S > llegada_s(NUM_PARADAS - 1) + DURACION_APARECER_S


def test_entrada_en_3d_con_cada_parada_de_cara():
    assert "perspective(" in CSS_ANIMACIONES and "preserve-3d" in CSS_ANIMACIONES
    assert "@keyframes carretera-3d" in CSS_ANIMACIONES
    for k in range(1, NUM_PARADAS + 1):
        assert f"@keyframes de-cara-{k}" in CSS_ANIMACIONES


def test_entrada_solo_la_primera_vez():
    estado = {}
    assert estado_animacion(estado, minimo=41) == (True, "")
    assert estado_animacion(estado, minimo=41) == (False, "")


def test_el_minimo_se_anima_solo_cuando_cambia():
    estado = {}
    estado_animacion(estado, minimo=41)
    entrada, clase = estado_animacion(estado, minimo=82)
    assert not entrada and clase in CLASES_CAMBIO
    assert estado_animacion(estado, minimo=82) == (False, "")


def test_dos_cambios_seguidos_alternan_la_clase_para_reiniciar_la_animacion():
    # Una animación CSS solo vuelve a empezar si cambia su nombre
    estado = {}
    estado_animacion(estado, minimo=41)
    _, primera = estado_animacion(estado, minimo=82)
    _, segunda = estado_animacion(estado, minimo=55)
    assert {primera, segunda} == set(CLASES_CAMBIO)


def test_cada_clase_de_cambio_usa_animaciones_distintas():
    for clase, contar in zip(CLASES_CAMBIO, ("contar", "contar-bis"), strict=False):
        assert f".parada.final.{clase} .cifra {{ animation: {contar} " in CSS_ANIMACIONES


@pytest.mark.parametrize("css", [CSS_ANIMACIONES, css_mapa()], ids=["pagina", "mapa"])
def test_solo_se_anima_transform_y_opacity(css):
    assert _propiedades_de_keyframes(css) <= PROPIEDADES_ANIMABLES


@pytest.mark.parametrize("css", [CSS_ANIMACIONES, css_mapa()], ids=["pagina", "mapa"])
def test_respeta_reducir_movimiento(css):
    assert "@media (prefers-reduced-motion: reduce)" in css


def test_cada_parada_tiene_su_momento_de_llegada():
    for k in range(1, NUM_PARADAS + 1):
        assert f".parada:nth-child({k})" in CSS_ANIMACIONES


def test_el_mapa_anima_cada_franja_de_distancia():
    css = css_mapa()
    for indice in range(4):
        assert f"path.franja-{indice}" in css
