"""Pruebas del mapa 3D del reparto (issue #11)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from ia_delivery.data import MATARO_LAT, MATARO_LON  # noqa: E402
from ia_delivery.gold import TablaGold, leer_gold  # noqa: E402
from mapa3d import (  # noqa: E402
    ALTURA_POR_UNIDAD_M,
    GROSOR_MAX_PX,
    GROSOR_MIN_PX,
    VistaMapa,
    datos_arcos,
    datos_columnas,
    hex_a_rgb,
    mapa_3d,
)
from paleta import FranjaDistancia  # noqa: E402

VELOCIDAD = 80


@pytest.fixture(scope="module")
def pedidos():
    return leer_gold(TablaGold.PEDIDOS)


def test_hex_a_rgb():
    assert hex_a_rgb("#0E7C86") == [14, 124, 134, 255]
    assert hex_a_rgb("#FFFFFF", alfa=128) == [255, 255, 255, 128]


def test_un_arco_por_pedido_desde_mataro(pedidos):
    arcos = datos_arcos(pedidos, VELOCIDAD)
    assert len(arcos) == len(pedidos) == 133
    assert (arcos["OrigenLat"] == MATARO_LAT).all() and (arcos["OrigenLon"] == MATARO_LON).all()


def test_arcos_del_color_de_su_franja_y_grosor_segun_la_carga(pedidos):
    arcos = datos_arcos(pedidos, VELOCIDAD)
    for fila in arcos.itertuples():
        assert fila.Color[:3] == hex_a_rgb(FranjaDistancia.de(fila.DistanciaKm).color)[:3]
    assert arcos["Grosor"].between(GROSOR_MIN_PX, GROSOR_MAX_PX).all()
    mas_cargado = arcos.loc[arcos["Unidades"].idxmax()]
    assert mas_cargado["Grosor"] == pytest.approx(GROSOR_MAX_PX)


def test_arcos_sin_fechas_para_poder_enviarlos_al_mapa(pedidos):
    arcos = datos_arcos(pedidos, VELOCIDAD)
    assert not any(str(t).startswith("datetime") for t in arcos.dtypes)
    assert {"Titulo", "Detalle"} <= set(arcos.columns)


def test_una_columna_por_destino_con_todas_las_unidades(pedidos):
    columnas = datos_columnas(pedidos)
    assert len(columnas) == pedidos["IdDestino"].nunique() == 127
    assert columnas["Unidades"].sum() == pedidos["Unidades"].sum()
    assert (columnas["Altura"] == columnas["Unidades"] * ALTURA_POR_UNIDAD_M).all()


def test_mapa_3d_con_arcos_y_columnas_y_vista_inclinada(pedidos):
    deck = mapa_3d(pedidos, VELOCIDAD)
    tipos = {capa.type for capa in deck.layers}
    assert {"ArcLayer", "ColumnLayer"} <= tipos
    assert deck.initial_view_state.pitch > 0
    json.loads(deck.to_json())  # se puede enviar al navegador


def test_grosor_de_los_arcos_en_pixeles(pedidos):
    # pydeck convierte los textos en expresiones: "pixels" sin envolver acaba como "@@=pixels"
    capas = json.loads(mapa_3d(pedidos, VELOCIDAD).to_json())["layers"]
    arcos = next(capa for capa in capas if capa["@@type"] == "ArcLayer")
    assert arcos["widthUnits"] == "pixels"


def test_la_etiqueta_de_mataro_admite_la_tilde(pedidos):
    # Sin characterSet "auto", deck.gl solo dibuja ASCII y sale «Matar»
    capas = json.loads(mapa_3d(pedidos, VELOCIDAD).to_json())["layers"]
    texto = next(capa for capa in capas if capa["@@type"] == "TextLayer")
    assert texto["characterSet"] == "auto"
    assert "sans-serif" in texto["fontFamily"]


def test_el_mapa_abre_en_3d():
    assert list(VistaMapa)[0] is VistaMapa.TRES_D
    assert all(vista.etiqueta for vista in VistaMapa)
