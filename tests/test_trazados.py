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
