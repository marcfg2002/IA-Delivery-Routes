"""Pruebas de los gráficos del análisis: se construyen con los datos Gold y resaltan al pasar el ratón."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from graficos import (  # noqa: E402
    boxplot_distancia,
    dispersion_distancia_unidades,
    histograma_unidades,
    mapa_calor_correlacion,
)

from ia_delivery.analisis import MetodoCorrelacion, matriz_correlacion  # noqa: E402
from ia_delivery.gold import TablaGold, leer_gold  # noqa: E402


@pytest.fixture(scope="module")
def pedidos():
    return leer_gold(TablaGold.PEDIDOS)


@pytest.fixture(scope="module")
def matriz():
    return matriz_correlacion(leer_gold(TablaGold.CORRELACIONES), MetodoCorrelacion.PEARSON)


@pytest.fixture(scope="module")
def graficos(pedidos, matriz):
    return {
        "histograma": histograma_unidades(pedidos),
        "boxplot": boxplot_distancia(pedidos),
        "dispersion": dispersion_distancia_unidades(pedidos),
        "mapa_calor": mapa_calor_correlacion(matriz),
    }


@pytest.mark.parametrize("nombre", ["histograma", "boxplot", "dispersion", "mapa_calor"])
def test_cada_grafico_resalta_al_pasar_el_raton(graficos, nombre):
    spec = json.dumps(graficos[nombre].to_dict())
    assert "pointerover" in spec


def test_mapa_calor_escribe_los_decimales_con_coma(matriz):
    spec = json.dumps(mapa_calor_correlacion(matriz).to_dict(), ensure_ascii=False)
    assert '"1,00"' in spec
