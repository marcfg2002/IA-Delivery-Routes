"""Precio del gasóleo a tiempo real y coste por km (combustible.py). Sin red: respuestas simuladas."""
import json

import pytest

import ia_delivery.combustible as cb


def _respuesta(*precios, resultado="OK"):
    return {"Fecha": "07/12/2026 3:27:01", "ResultadoConsulta": resultado,
            "ListaEESSPrecio": [{"PrecioProducto": p} for p in precios]}


def test_mediana_del_gasoleo_con_coma_decimal_y_sin_vacios():
    precio = cb.precio_de_respuesta(_respuesta("1,649", "1,700", "", "1,800", "9,999"))
    assert precio.eur_litro == pytest.approx(1.75)  # mediana: no la mueve una gasolinera rarísima
    assert precio.gasolineras == 4 and precio.en_directo


def test_respuesta_con_error_o_sin_precios():
    with pytest.raises(ValueError):
        cb.precio_de_respuesta(_respuesta("1,6", resultado="Error"))
    with pytest.raises(ValueError):
        cb.precio_de_respuesta(_respuesta("", ""))


def test_coste_km_otros_costes_mas_combustible():
    assert cb.coste_km(1.5, consumo_l_100km=30, otros_eur_km=1.0) == pytest.approx(1.45)
    with pytest.raises(ValueError):
        cb.coste_km(0)


def test_guardar_y_leer_ida_y_vuelta(tmp_path):
    precio = cb.PrecioGasoleo(1.719, "07/12/2026 3:27:59", 11338, en_directo=True)
    cb.guardar_precio(precio, tmp_path)
    leido = cb.leer_precio_guardado(tmp_path)
    assert leido.eur_litro == 1.719 and leido.gasolineras == 11338
    assert not leido.en_directo  # lo guardado nunca es «de hoy»


def test_si_el_ministerio_no_responde_usa_el_ultimo_guardado(tmp_path, monkeypatch):
    cb.guardar_precio(cb.PrecioGasoleo(1.6, "01/12/2026 8:00:00", 100), tmp_path)

    def caido(timeout_s):
        raise OSError("HTTP Error 503: Service Unavailable")

    monkeypatch.setattr(cb, "descargar_precio", caido)
    precio = cb.precio_gasoleo(tmp_path)
    assert precio.eur_litro == 1.6 and not precio.en_directo


def test_precio_guardado_en_el_repositorio_es_razonable():
    precio = cb.leer_precio_guardado()
    assert 0.8 < precio.eur_litro < 3 and precio.gasolineras > 1000
