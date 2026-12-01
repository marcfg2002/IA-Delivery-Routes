"""Pruebas del formato de cifras en español (puntos de miles y coma decimal)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from formato import decimal, miles  # noqa: E402


@pytest.mark.parametrize("valor, texto", [(819617, "819.617"), (41, "41"), (20000.4, "20.000"), (0, "0")])
def test_miles(valor, texto):
    assert miles(valor) == texto


@pytest.mark.parametrize("valor, decimales, texto", [(-0.9466, 2, "-0,95"), (20.0, 1, "20,0"), (1, 2, "1,00")])
def test_decimal(valor, decimales, texto):
    assert decimal(valor, decimales) == texto
