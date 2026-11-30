"""Pruebas unitarias de las correlaciones (Pearson, Spearman y Kendall)."""
import numpy as np
import pandas as pd
import pytest

from ia_delivery.analisis import (
    MetodoCorrelacion,
    correlaciones,
    matriz_correlacion,
    relacion_mas_fuerte,
)


@pytest.fixture
def df():
    x = np.arange(1, 21, dtype=float)
    return pd.DataFrame({"x": x, "doble": 2 * x, "inversa": -x, "cubo": x ** 3})


def test_metodo_desde_clave():
    assert MetodoCorrelacion.desde_clave("spearman") is MetodoCorrelacion.SPEARMAN
    with pytest.raises(ValueError):
        MetodoCorrelacion.desde_clave("coseno")


def test_cada_metodo_tiene_etiqueta_y_descripcion():
    for metodo in MetodoCorrelacion:
        assert metodo.etiqueta and metodo.descripcion


def test_formato_largo_con_los_tres_metodos(df):
    largo = correlaciones(df, ["x", "doble", "inversa"])
    assert list(largo.columns) == ["Metodo", "Variable1", "Variable2", "Valor"]
    assert set(largo["Metodo"]) == {m.clave for m in MetodoCorrelacion}
    assert len(largo) == 3 * 3 * 3  # 3 métodos x matriz 3x3


def test_relacion_directa_e_inversa_perfectas(df):
    m = matriz_correlacion(correlaciones(df, ["x", "doble", "inversa"]), MetodoCorrelacion.PEARSON)
    assert m.loc["x", "doble"] == pytest.approx(1.0)
    assert m.loc["x", "inversa"] == pytest.approx(-1.0)


def test_spearman_ve_la_relacion_monotona_que_pearson_no(df):
    largo = correlaciones(df, ["x", "cubo"])
    pearson = matriz_correlacion(largo, MetodoCorrelacion.PEARSON).loc["x", "cubo"]
    spearman = matriz_correlacion(largo, MetodoCorrelacion.SPEARMAN).loc["x", "cubo"]
    kendall = matriz_correlacion(largo, MetodoCorrelacion.KENDALL).loc["x", "cubo"]
    assert pearson < 0.95
    assert spearman == pytest.approx(1.0)
    assert kendall == pytest.approx(1.0)


def test_relacion_mas_fuerte_ignora_la_diagonal_y_mira_el_valor_absoluto():
    rng = np.random.default_rng(0)
    x = np.arange(50, dtype=float)
    df = pd.DataFrame({"x": x, "ruido": rng.normal(size=50), "opuesta": -x + rng.normal(scale=0.1, size=50)})
    a, b, valor = relacion_mas_fuerte(correlaciones(df, ["x", "ruido", "opuesta"]), MetodoCorrelacion.PEARSON)
    assert {a, b} == {"x", "opuesta"}
    assert valor == pytest.approx(-1.0, abs=0.01)


def test_matriz_cuadrada_simetrica_y_diagonal_uno(df):
    variables = ["x", "doble", "cubo"]
    m = matriz_correlacion(correlaciones(df, variables), MetodoCorrelacion.KENDALL)
    assert list(m.index) == variables and list(m.columns) == variables
    assert np.allclose(np.diag(m.values), 1.0)
    assert np.allclose(m.values, m.values.T)
