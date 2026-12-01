"""
Capa Gold: las tablas ya preparadas que lee el simulador.

Regla de clase: «el dashboard nunca hace ingeniería de datos, solo lee».
Por eso los cálculos se hacen aquí, una vez, y se guardan en Parquet:

    Bronze  data/raw/        script SQL original (no se modifica nunca)
    Silver  data/processed/  una tabla CSV por tabla de la BBDD (sql_loader)
    Gold    data/gold/       pedidos, calidad de datos, outliers y correlaciones (este módulo)

Uso (desde la raíz del proyecto, con PYTHONPATH=src):
    python -m ia_delivery.gold
"""
from __future__ import annotations

import sys
from enum import Enum
from pathlib import Path

import pandas as pd

from ia_delivery.analisis import correlaciones
from ia_delivery.calidad import detalle_outliers, resumen_calidad
from ia_delivery.data import PROCESSED_DIR, ROOT, build_orders, load_tables

GOLD_DIR = ROOT / "data" / "gold"
COMANDO_GOLD = "python -m ia_delivery.gold"


class TablaGold(Enum):
    """Tablas de la capa Gold y su archivo Parquet."""

    PEDIDOS = "pedidos"
    CALIDAD = "calidad"
    OUTLIERS = "outliers"
    CORRELACIONES = "correlaciones"

    @property
    def archivo(self) -> str:
        return f"{self.value}.parquet"


def pedidos_gold(tablas: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Una fila por pedido (build_orders) con el nombre de su provincia."""
    provincias = tablas["Provincias"].set_index("IdProvincia")["Nombre"]
    pedidos = build_orders(tablas)
    return pedidos.assign(Provincia=pedidos["IdProvincia"].map(provincias))


def construir_gold(tablas: dict[str, pd.DataFrame]) -> dict[TablaGold, pd.DataFrame]:
    """Calcula todas las tablas Gold a partir de las tablas Silver."""
    pedidos = pedidos_gold(tablas)
    return {
        TablaGold.PEDIDOS: pedidos,
        TablaGold.CALIDAD: resumen_calidad(tablas),
        TablaGold.OUTLIERS: detalle_outliers(tablas),
        TablaGold.CORRELACIONES: correlaciones(pedidos),
    }


def guardar_gold(gold: dict[TablaGold, pd.DataFrame], gold_dir: str | Path = GOLD_DIR) -> list[Path]:
    """Escribe cada tabla en su Parquet y devuelve las rutas escritas."""
    gold_dir = Path(gold_dir)
    gold_dir.mkdir(parents=True, exist_ok=True)
    rutas = []
    for tabla, df in gold.items():
        ruta = gold_dir / tabla.archivo
        df.to_parquet(ruta, index=False)
        rutas.append(ruta)
    return rutas


def leer_gold(tabla: TablaGold, gold_dir: str | Path = GOLD_DIR) -> pd.DataFrame:
    """Lee una tabla Gold. Si no se ha generado, explica cómo hacerlo."""
    ruta = Path(gold_dir) / tabla.archivo
    if not ruta.exists():
        raise FileNotFoundError(f"Falta {ruta}. Genera la capa Gold con: {COMANDO_GOLD}")
    return pd.read_parquet(ruta)


def main(argv: list[str]) -> None:
    silver_dir = Path(argv[0]) if argv else PROCESSED_DIR
    gold_dir = Path(argv[1]) if len(argv) > 1 else GOLD_DIR
    for ruta in guardar_gold(construir_gold(load_tables(silver_dir)), gold_dir):
        print(f"Escrito {ruta.relative_to(ROOT) if ruta.is_relative_to(ROOT) else ruta}")


if __name__ == "__main__":
    main(sys.argv[1:])
