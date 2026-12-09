"""Prueba de integración del simulador: la app arranca y muestra los datos sin errores."""
import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from ia_delivery.analisis import MetodoCorrelacion

APP = Path(__file__).resolve().parents[1] / "app" / "app.py"


@pytest.fixture(autouse=True)
def sin_internet_para_el_gasoleo(monkeypatch):
    """Los tests no dependen del Ministerio: se usa el precio guardado en la capa Gold."""
    import ia_delivery.combustible as cb

    def sin_red(timeout_s=None):
        raise OSError("sin red en los tests")

    monkeypatch.setattr(cb, "descargar_precio", sin_red)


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


def test_boton_calcular_muestra_el_plan_de_rutas():
    at = AppTest.from_file(str(APP), default_timeout=180).run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    html = _html(at)
    camiones = int(re.search(r'<div class="cifra ruta">(\d+)</div>', html).group(1))
    assert camiones >= _minimo_camiones(at)
    assert "133/133" in html  # todos los pedidos servidos
    assert "Todos los pedidos llegan antes de caducar." in html
    assert len(at.dataframe[0].value) == camiones  # sin espera, un viaje por camión: una fila cada uno


def test_un_csv_valido_calcula_todos_los_pedidos_reales(monkeypatch):
    import ia_delivery.optimizador as optimizador
    from ia_delivery.gold import TablaGold, leer_gold

    columnas = [
        "IdPedido", "IdDestino", "Unidades", "MargenJITDias", "Latitud", "Longitud",
        "FechaListo", "Provincia",
    ]
    csv = leer_gold(TablaGold.PEDIDOS)[columnas].to_csv(index=False).encode("utf-8")
    resolver_real = optimizador.resolver
    llamadas = []

    def registrar_resolucion(*args, **kwargs):
        llamadas.append(args[0])
        return resolver_real(*args, **kwargs)

    monkeypatch.setattr(optimizador, "resolver", registrar_resolucion)
    at = AppTest.from_file(str(APP), default_timeout=240).run()
    at.file_uploader(key="pedidos_csv_subido").upload("pedidos.csv", csv, "text/csv").run()
    at.sidebar.button[0].click().run()

    assert not at.exception
    assert "133/133" in _html(at)
    assert len(llamadas) == 1


def test_un_csv_con_columnas_ausentes_muestra_error_sin_romper():
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    at.file_uploader(key="pedidos_csv_subido").upload(
        "pedidos.csv", b"IdPedido,Unidades\n1,10\n", "text/csv"
    ).run()

    assert not at.exception
    assert any("Faltan columnas necesarias" in error.value for error in at.error)
    assert '<span class="sr">133</span>' in _html(at)


def test_un_destino_nuevo_usa_linea_recta_y_no_rompe_el_mapa(monkeypatch):
    import ia_delivery.trazados as trazados

    monkeypatch.setattr(trazados, "trazado_ruta", lambda *args, **kwargs: None)
    csv = (
        b"IdPedido,IdDestino,Unidades,MargenJITDias,Latitud,Longitud\n"
        b"1,999999,100,7,41.55,2.50\n"
        b"2,999999,200,7,41.56,2.60\n"
    )
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    at.file_uploader(key="pedidos_csv_subido").upload("pedidos.csv", csv, "text/csv").run()

    assert any("en línea recta" in aviso.value for aviso in at.info)
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert "2/2" in _html(at)
    assert "km en línea recta" in _html(at)


def test_boton_vuelve_a_los_pedidos_reales():
    csv = (
        b"IdPedido,IdDestino,Unidades,MargenJITDias,Latitud,Longitud\n"
        b"1,999999,100,7,41.55,2.50\n"
    )
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    at.file_uploader(key="pedidos_csv_subido").upload("pedidos.csv", csv, "text/csv").run()
    at.sidebar.button[1].click().run()

    assert not at.exception
    assert '<span class="sr">133</span>' in _html(at)


def test_con_espera_un_camion_hace_varios_viajes():
    at = AppTest.from_file(str(APP), default_timeout=240).run()
    at.sidebar.select_slider[0].set_value(48).run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    html = _html(at)
    camiones = int(re.search(r'<div class="cifra ruta">(\d+)</div>', html).group(1))
    viajes = int(re.search(r'<div class="cifra">(\d+)</div><div class="que">viajes', html).group(1))
    assert camiones < viajes  # algún camión repite
    assert "133/133" in html
    rutas = at.dataframe[0].value
    assert len(rutas) == viajes and (rutas["Holgura"] >= 0).all()  # nada llega caducado


def test_si_cambia_la_flota_el_plan_queda_viejo():
    at = AppTest.from_file(str(APP), default_timeout=180).run()
    at.sidebar.button[0].click().run()
    at.sidebar.number_input[1].set_value(70).run()
    assert 'class="plan viejo"' in _html(at)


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


def test_pestanas_de_analisis_y_calidad():
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert [t.label for t in at.tabs] == ["Mapa", "Rutas", "Pedidos", "Análisis", "Calidad de datos", "Cómo funciona"]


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


def test_sin_conexion_a_osrm_las_rutas_siguen_las_carreteras(monkeypatch):
    """Como en Render, donde el servidor público de OSRM no responde: el mapa usa los tramos
    guardados en la capa Gold y no hace falta ninguna petición."""
    import ia_delivery.trazados as tz

    def sin_red(*args, **kwargs):
        raise AssertionError("no debería pedir nada a OSRM con la flota por defecto")

    monkeypatch.setattr(tz, "trazado_ruta", sin_red)
    at = AppTest.from_file(str(APP), default_timeout=180).run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    html = _html(at)
    assert "Las líneas son las rutas de cada camión por carretera.</span>" in html
    assert "discontinua" not in html


def test_con_los_valores_por_defecto_usa_el_plan_guardado(monkeypatch):
    # Como en Render: aunque calcular en directo diera otra cosa, sale el plan guardado (44)
    import ia_delivery.optimizador as opt

    def sin_calcular(*args, **kwargs):
        raise AssertionError("con los valores por defecto no se tiene que calcular en directo")

    monkeypatch.setattr(opt, "resolver", sin_calcular)
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert '<div class="cifra ruta">44</div>' in _html(at)
    assert '<span class="sr">133</span>' in _html(at)
    assert not at.info


def test_coste_con_el_gasoleo_de_hoy_o_fijo():
    from ia_delivery.combustible import coste_km, leer_precio_guardado

    at = AppTest.from_file(str(APP), default_timeout=60).run()
    at.sidebar.button[0].click().run()
    html = _html(at)
    assert "último guardado" in html  # sin red: el precio de la capa Gold, diciendo de qué día es
    con_gasoleo = int(re.search(r'<div class="cifra">([\d.]+) €</div>', html).group(1).replace(".", ""))
    assert round(coste_km(leer_precio_guardado().eur_litro), 2) > 0

    at.sidebar.radio(key="modo_coste").set_value("fijo").run()
    at.sidebar.button[0].click().run()
    fijo = int(re.search(r'<div class="cifra">([\d.]+) €</div>', _html(at)).group(1).replace(".", ""))
    assert fijo == 78169  # 65.141 km × 1,20 €/km, como en la documentación
    assert con_gasoleo != fijo


def test_la_bbdd_grande_usa_su_plan_guardado_de_5000_pedidos(monkeypatch):
    """Con la BBDD grande y los valores por defecto sale su plan guardado, sin calcular ni pedir a OSRM."""
    import ia_delivery.optimizador as opt
    import ia_delivery.trazados as trazados

    def sin_calcular(*args, **kwargs):
        raise AssertionError("con los valores por defecto no se tiene que calcular en directo")

    monkeypatch.setattr(opt, "resolver", sin_calcular)
    monkeypatch.setattr(trazados, "trazado_ruta", sin_calcular)
    at = AppTest.from_file(str(APP), default_timeout=180).run()
    at.sidebar.radio(key="bbdd").set_value("grande").run()
    assert '<span class="sr">5.000</span>' in _html(at)

    at.sidebar.button[0].click().run()
    assert not at.exception
    html = _html(at)
    assert "5000/5000" in html  # todos servidos
    assert "Todos los pedidos llegan antes de caducar." in html
    assert "km en línea recta" in html and "línea recta discontinua" in html
