"""
Capa Gold: las tablas ya preparadas que lee el simulador.

Regla de clase: «el dashboard nunca hace ingeniería de datos, solo lee».
Por eso los cálculos se hacen aquí, una vez, y se guardan en Parquet:

    Bronze  data/raw/        script SQL original (no se modifica nunca)
    Silver  data/processed/  una tabla CSV por tabla de la BBDD (sql_loader)
    Gold    data/gold/       pedidos, calidad de datos, outliers, correlaciones y la matriz
                             de km por carretera (este módulo)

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
from ia_delivery.carreteras import cargar_matriz_carretera
from ia_delivery.data import PROCESSED_DIR, ROOT, build_orders, load_tables
from ia_delivery.distancias import ORIGEN_ETIQUETA
from ia_delivery.trazados import CSV_TRAMOS

GOLD_DIR = ROOT / "data" / "gold"
COMANDO_GOLD = "python -m ia_delivery.gold"


class TablaGold(Enum):
    """Tablas de la capa Gold y su archivo Parquet."""

    PEDIDOS = "pedidos"
    CALIDAD = "calidad"
    OUTLIERS = "outliers"
    CORRELACIONES = "correlaciones"
    CARRETERA_KM = "carretera_km"  # matriz (Mataró + destinos) x (Mataró + destinos)
    TRAMOS_CARRETERA = "tramos_carretera"  # forma de los tramos por carretera (OSRM), para el mapa

    @property
    def archivo(self) -> str:
        """Nombre del archivo Parquet de la tabla."""
        return f"{self.value}.parquet"


def pedidos_gold(tablas: dict[str, pd.DataFrame], km_carretera: pd.DataFrame) -> pd.DataFrame:
    """Una fila por pedido (build_orders) con su provincia y los km por carretera desde Mataró."""
    provincias = tablas["Provincias"].set_index("IdProvincia")["Nombre"]
    pedidos = build_orders(tablas)
    resultado = pedidos.assign(
        Provincia=pedidos["IdProvincia"].map(provincias),
        CarreteraKm=pedidos["IdDestino"].map(km_carretera.loc[ORIGEN_ETIQUETA]),
    )
    return _normalizar_fechas(resultado)


def _normalizar_fechas(datos: pd.DataFrame) -> pd.DataFrame:
    """Usa microsegundos para que las fechas sean estables entre Pandas y Parquet."""
    columnas = datos.select_dtypes(include=["datetime"]).columns
    if not len(columnas):
        return datos
    normalizados = datos.copy()
    for columna in columnas:
        normalizados[columna] = normalizados[columna].astype("datetime64[us]")
    return normalizados


def matriz_a_tabla(matriz: pd.DataFrame) -> pd.DataFrame:
    """Parquet solo admite nombres de columna de texto: «Mataró», «12», «57»…"""
    tabla = matriz.copy()
    tabla.columns = [str(c) for c in tabla.columns]
    return tabla.reset_index(names="Desde").astype({"Desde": str})


def tabla_a_matriz(tabla: pd.DataFrame) -> pd.DataFrame:
    """Lo contrario de `matriz_a_tabla`: índice y columnas «Mataró», 12, 57…"""
    etiqueta = lambda e: e if e == ORIGEN_ETIQUETA else int(e)  # noqa: E731
    matriz = tabla.set_index("Desde")
    matriz.index = [etiqueta(e) for e in matriz.index]
    matriz.columns = [etiqueta(c) for c in matriz.columns]
    return matriz


def tramos_carretera() -> pd.DataFrame:
    """Geometría de los tramos por carretera (`python -m ia_delivery.trazados`), o vacía si no está."""
    if not CSV_TRAMOS.exists():
        return pd.DataFrame({"Desde": pd.Series(dtype=str), "Hasta": pd.Series(dtype=str),
                             "Geometria": pd.Series(dtype=str)})
    return pd.read_csv(CSV_TRAMOS, dtype=str, keep_default_na=False)


def construir_gold(tablas: dict[str, pd.DataFrame]) -> dict[TablaGold, pd.DataFrame]:
    """Calcula todas las tablas Gold a partir de las tablas Silver."""
    km_carretera, _ = cargar_matriz_carretera()
    pedidos = pedidos_gold(tablas, km_carretera)
    return {
        TablaGold.PEDIDOS: pedidos,
        TablaGold.CALIDAD: resumen_calidad(tablas),
        TablaGold.OUTLIERS: detalle_outliers(tablas),
        TablaGold.CORRELACIONES: correlaciones(pedidos),
        TablaGold.CARRETERA_KM: matriz_a_tabla(km_carretera),
        TablaGold.TRAMOS_CARRETERA: tramos_carretera(),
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
    """Lee una tabla Gold con precisión temporal estable. Si falta, explica cómo generarla."""
    ruta = Path(gold_dir) / tabla.archivo
    if not ruta.exists():
        raise FileNotFoundError(f"Falta {ruta}. Genera la capa Gold con: {COMANDO_GOLD}")
    return _normalizar_fechas(pd.read_parquet(ruta))


def leer_matriz_carretera(gold_dir: str | Path = GOLD_DIR) -> pd.DataFrame:
    """Matriz de km por carretera de la capa Gold, lista para el optimizador."""
    return tabla_a_matriz(leer_gold(TablaGold.CARRETERA_KM, gold_dir))


def main(argv: list[str]) -> None:
    """Construye la capa Gold desde la Silver y la guarda en data/gold."""
    silver_dir = Path(argv[0]) if argv else PROCESSED_DIR
    gold_dir = Path(argv[1]) if len(argv) > 1 else GOLD_DIR
    for ruta in guardar_gold(construir_gold(load_tables(silver_dir)), gold_dir):
        print(f"Escrito {ruta.relative_to(ROOT) if ruta.is_relative_to(ROOT) else ruta}")


if __name__ == "__main__":
    main(sys.argv[1:])
