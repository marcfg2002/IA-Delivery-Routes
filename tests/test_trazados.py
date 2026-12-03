"""Pruebas del trazado por carretera de los viajes (sin llamar a OSRM)."""
import io
import json

import pytest

from ia_delivery import trazados as tz

MATARO = (41.5381, 2.4445)
LLEIDA = (41.6176, 0.6200)


def test_descodifica_el_ejemplo_de_google():
    # Ejemplo de la documentación del formato «encoded polyline»
    assert tz.decodificar_polyline("_p~iF~ps|U_ulLnnqC_mqNvxq`@") == [
        (38.5, -120.2), (40.7, -120.95), (43.252, -126.453)]


def _respuesta(datos):
    class Respuesta(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    return Respuesta(json.dumps(datos).encode())


def test_pide_la_ruta_con_las_paradas_en_orden(monkeypatch):
    pedidas = []

    def falso_urlopen(solicitud, timeout):
        pedidas.append(solicitud)
        return _respuesta({"code": "Ok", "routes": [{"geometry": "_p~iF~ps|U_ulLnnqC_mqNvxq`@"}]})

    monkeypatch.setattr(tz.urllib.request, "urlopen", falso_urlopen)
    forma = tz.trazado_ruta([MATARO, LLEIDA, MATARO])
    assert forma[0] == (38.5, -120.2) and len(forma) == 3
    # OSRM espera lon,lat y en el mismo orden que el viaje
    assert "2.444500,41.538100;0.620000,41.617600;2.444500,41.538100" in pedidas[0].full_url
    assert pedidas[0].get_header("User-agent") == tz.USER_AGENT
    assert pedidas[0].get_header("Referer") == tz.REFERER


@pytest.mark.parametrize("error", [OSError("sin internet"), TimeoutError()])
def test_si_osrm_no_responde_devuelve_none_y_registra_la_causa(monkeypatch, error, caplog):
    def falla(solicitud, timeout):
        raise error

    monkeypatch.setattr(tz.urllib.request, "urlopen", falla)
    assert tz.trazado_ruta([MATARO, LLEIDA, MATARO]) is None
    assert "Falló la petición a OSRM" in caplog.text


def test_si_osrm_no_encuentra_ruta_devuelve_none(monkeypatch):
    monkeypatch.setattr(tz.urllib.request, "urlopen",
                        lambda url, timeout: _respuesta({"code": "NoRoute", "routes": []}))
    assert tz.trazado_ruta([MATARO, LLEIDA]) is None


def test_un_trazado_por_viaje_en_el_mismo_orden(monkeypatch):
    monkeypatch.setattr(tz, "trazado_ruta", lambda paradas: [paradas[1]])
    viajes = [(MATARO, (40.0, -3.0), MATARO), (MATARO, LLEIDA, MATARO), (MATARO, MATARO)]
    assert tz.trazados(viajes) == [[(40.0, -3.0)], [LLEIDA], [MATARO]]


# --- Tramos guardados (lo que usa el simulador, también en Render) ---------------------------

def _km(valores):
    import pandas as pd
    etiquetas = ["Mataró", 1, 2, 3]
    return pd.DataFrame(valores, index=etiquetas, columns=etiquetas)


def test_tramos_a_descargar_mataro_con_todos_y_destinos_cercanos():
    km = _km([[0, 100, 200, 900],
              [100, 0, 120, 800],
              [200, 120, 0, 700],
              [900, 800, 700, 0]])
    parejas = tz.tramos_a_descargar(km, max_km=350)
    assert ("Mataró", 1) in parejas and ("Mataró", 3) in parejas  # Mataró con todos
    assert (1, 2) in parejas                                      # cerca: se guarda
    assert (1, 3) not in parejas and (2, 3) not in parejas        # lejos: no


def test_un_viaje_se_monta_con_sus_tramos_en_los_dos_sentidos():
    # «_p~iF~ps|U_ulLnnqC» son dos puntos: (38.5, -120.2) y (40.7, -120.95)
    tramos = tz.indice_tramos(__import__("pandas").DataFrame({
        "Desde": ["Mataró"], "Hasta": ["1"], "Geometria": ["_p~iF~ps|U_ulLnnqC"]}))
    puntos, rectos = tz.trazado_viaje(["Mataró", 1, "Mataró"], [MATARO, LLEIDA, MATARO], tramos, en_vivo=False)
    assert rectos == 0
    # ida: el tramo tal cual; vuelta: el mismo tramo al revés
    assert (38.5, -120.2) in puntos and (40.7, -120.95) in puntos
    assert puntos.index((40.7, -120.95)) < len(puntos) - 1


def test_si_falta_un_tramo_y_no_hay_conexion_va_en_linea_recta():
    puntos, rectos = tz.trazado_viaje(["Mataró", 1, "Mataró"], [MATARO, LLEIDA, MATARO], {}, en_vivo=False)
    assert rectos == 2 and puntos == [MATARO, LLEIDA, MATARO]


def test_dos_pedidos_al_mismo_destino_no_anaden_tramo():
    puntos, rectos = tz.trazado_viaje(["Mataró", 1, 1, "Mataró"], [MATARO, LLEIDA, LLEIDA, MATARO], {},
                                      en_vivo=False)
    assert rectos == 2


def test_los_tramos_guardados_cubren_a_mataro_con_todos_los_destinos():
    from ia_delivery.carreteras import cargar_matriz_carretera

    tabla = __import__("pandas").read_csv(tz.CSV_TRAMOS, dtype=str, keep_default_na=False)
    km, _ = cargar_matriz_carretera()
    con_geometria = set(tabla.loc[tabla["Geometria"] != "", "Hasta"][tabla["Desde"] == "Mataró"])
    assert {str(d) for d in km.index[1:]} <= con_geometria
