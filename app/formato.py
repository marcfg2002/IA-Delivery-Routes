"""Cifras según el idioma: en español y catalán, punto para los miles y coma para los decimales; en inglés, al revés."""
from __future__ import annotations

from idiomas import idioma

# idioma -> (separador de miles, separador decimal)
SEPARADORES = {"es": (".", ","), "ca": (".", ","), "en": (",", ".")}


def separador_miles() -> str:
    """Separador de miles del idioma activo."""
    return SEPARADORES[idioma()][0]


def miles(valor: float) -> str:
    """819617 -> "819.617" (es, ca) o "819,617" (en), redondeado a entero."""
    return f"{valor:,.0f}".replace(",", separador_miles())


def decimal(valor: float, decimales: int = 2) -> str:
    """-0.9466 -> "-0,95" (es, ca) o "-0.95" (en)."""
    return f"{valor:.{decimales}f}".replace(".", SEPARADORES[idioma()][1])
