"""Prueba de integración del simulador: la app arranca y muestra los datos sin errores."""
import re
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

from ia_delivery.analisis import MetodoCorrelacion

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from mapa3d import VistaMapa  # noqa: E402

APP = Path(__file__).resolve().parents[1] / "app" / "app.py"


def _html(at) -> str:
    return " ".join(m.value for m in at.markdown)


def _minimo_camiones(at) -> int:
    patron = r'parada final[^"]*"><div class="punto"></div><div class="valor"><span class="sr">(\d+)</span>'
    return int(re.search(patron, _html(at)).group(1))


def test_app_arranca_sin_errores():
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not at.exception
    html = _html(at)
    assert "Planificador de rutas" in html
    assert '<span class="sr">133</span>' in html  # pedidos pendientes (cifra animada, texto real oculto)


def test_boton_calcular_avisa_que_falta_el_optimizador():
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert "todavía no está conectado" in at.info[0].value


def test_minimo_de_camiones_cambia_con_la_capacidad():
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    antes = _minimo_camiones(at)
    at.sidebar.number_input[0].set_value(10000).run()
    assert _minimo_camiones(at) > antes


def test_entrada_animada_solo_la_primera_vez():
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert 'class="tira intro"' in _html(at)
    assert 'class="camino"' in _html(at)
    at.run()
    assert 'class="tira intro"' not in _html(at)
    assert 'class="tira"' in _html(at)


def test_el_minimo_se_anima_al_cambiar_la_capacidad():
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert "parada final cambio-" not in _html(at)
    at.sidebar.number_input[0].set_value(10000).run()
    assert "parada final cambio-" in _html(at)
    at.run()
    assert "parada final cambio-" not in _html(at)


def test_mapa_abre_en_3d_y_se_puede_pasar_a_2d():
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert at.radio(key="vista_mapa").value is VistaMapa.TRES_D
    assert "La altura de cada columna" in _html(at)
    at.radio(key="vista_mapa").set_value(VistaMapa.DOS_D).run()
    assert not at.exception
    assert "El tamaño del punto indica las unidades del pedido" in _html(at)


def test_pestanas_de_analisis_y_calidad():
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert [t.label for t in at.tabs] == ["Mapa", "Pedidos", "Análisis", "Calidad de datos", "Cómo funciona"]


def test_analisis_cambia_de_coeficiente_de_correlacion():
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert "Con Pearson, la relación más fuerte" in _html(at)
    at.radio(key="metodo_correlacion").set_value(MetodoCorrelacion.KENDALL).run()
    assert not at.exception
    assert "Con Kendall, la relación más fuerte" in _html(at)


def test_calidad_de_datos_resume_las_seis_tablas():
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    html = _html(at)
    # 500 clientes + 1.500 destinos + 17.689 líneas + 133 pedidos + 10.000 productos + 47 provincias
    assert "6 tablas y 29.869 filas revisadas, sin valores vacíos ni filas repetidas" in html
    assert "Un outlier no es un error" in html
