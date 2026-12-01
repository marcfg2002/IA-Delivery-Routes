"""Cifras en formato español: punto para los miles y coma para los decimales."""
from __future__ import annotations


def miles(valor: float) -> str:
    """819617 -> "819.617" (redondeado a entero)."""
    return f"{valor:,.0f}".replace(",", ".")


def decimal(valor: float, decimales: int = 2) -> str:
    """-0.9466 -> "-0,95"."""
    return f"{valor:.{decimales}f}".replace(".", ",")
