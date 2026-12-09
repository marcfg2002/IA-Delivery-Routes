"""
Base de datos grande: la misma BBDD de los profes, pero con 5.000 pedidos.

La BBDD que nos dieron (data/raw/BDIADelivery_MySQL.sql) tiene 133 pedidos, aunque los scripts con
los que se generó (MySQLWorkbench.txt) están preparados para 5.000 pedidos de 200 líneas. Aquí
hacemos esa versión grande para comprobar que el optimizador también aguanta ese volumen:

  - Clientes, Provincias, Destinos y Productos: se copian tal cual de la BBDD de los profes.
  - Pedidos: 5.000, con el cliente (1..500) y el destino (1..1.500) al azar, como en el script.
  - LineasPedido: 200 por pedido, con el producto (1..1.000) y la cantidad al azar con las mismas
    probabilidades que el script (60 % de 1 a 25; si no, 90 % de 25 a 124; si no, de 125 a 500).

Lleva una semilla fija, así que siempre sale la misma BBDD. La BBDD de los profes no se toca: la
grande se escribe aparte, comprimida (data/bbdd_5000/BDIADelivery_5000_MySQL.sql.gz), y la lee el
mismo `sql_loader.py`.

Con 1.500 destinos no tenemos los km por carretera (solo están los de los 127 destinos de la BBDD
real), así que el optimizador usa la línea recta.

Ejecución (desde la raíz del proyecto, con PYTHONPATH=src):
    python -m ia_delivery.bbdd_grande            # BBDD, pedidos de la capa Gold y planes
    python -m ia_delivery.bbdd_grande --solo-sql # solo la BBDD
"""
from __future__ import annotations

import gzip
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from ia_delivery.data import ROOT
from ia_delivery.gold import pedidos_gold
from ia_delivery.optimizador import CAPACIDAD_POR_DEFECTO, COSTE_KM, VELOCIDAD_KMH, resolver
from ia_delivery.planes import ARCHIVO_PLANES, ESPERAS_H, TIEMPO_PLANES_S, clave, plan_a_tabla
from ia_delivery.sql_loader import DEFAULT_SQL, parse_sql_dump

CARPETA = ROOT / "data" / "bbdd_5000"
SQL_GRANDE = CARPETA / "BDIADelivery_5000_MySQL.sql.gz"
PEDIDOS_GRANDE = CARPETA / "pedidos.parquet"
PLANES_GRANDE = CARPETA / ARCHIVO_PLANES

NUM_PEDIDOS = 5000
LINEAS_POR_PEDIDO = 200
NUM_CLIENTES = 500
NUM_DESTINOS = 1500
NUM_PRODUCTOS_EN_LINEAS = 1000  # el script solo usa los productos 1..1000 en las líneas
FECHA_PEDIDO = "2026-11-25 17:26:37"  # la misma que los pedidos de la BBDD de los profes
SEMILLA = 2026
FILAS_POR_INSERT = 1000  # como la exportación de los profes

INICIO_PEDIDOS = "-- Datos de Pedidos"
FINAL = "COMMIT;\n\nSET UNIQUE_CHECKS = 1;"


def cantidades(rng: np.random.Generator, n: int) -> np.ndarray:
    """Cantidades de las líneas con las probabilidades del script de los profes.

    En el script, cada WHEN tira un RAND() nuevo: 60 % de 1 a 25; del resto, 90 % de 25 a 124;
    y si no, de 125 a 500.
    """
    pequena = rng.random(n) < 0.60
    mediana = rng.random(n) < 0.90
    return np.where(pequena, rng.integers(1, 26, n),
                    np.where(mediana, rng.integers(25, 125, n), rng.integers(125, 501, n)))


def pedidos_y_lineas(num_pedidos: int = NUM_PEDIDOS, lineas: int = LINEAS_POR_PEDIDO,
                     semilla: int = SEMILLA) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Las tablas Pedidos y LineasPedido nuevas, como las haría el script de los profes."""
    rng = np.random.default_rng(semilla)
    pedidos = pd.DataFrame({
        "IdPedido": np.arange(1, num_pedidos + 1),
        "FechaPedido": FECHA_PEDIDO,
        "IdCliente": rng.integers(1, NUM_CLIENTES + 1, num_pedidos),
        "IdDestino": rng.integers(1, NUM_DESTINOS + 1, num_pedidos),
    })
    total = num_pedidos * lineas
    lineas_pedido = pd.DataFrame({
        "IdPedido": np.repeat(pedidos["IdPedido"].to_numpy(), lineas),
        "NumeroLinea": np.tile(np.arange(1, lineas + 1), num_pedidos),
        "IdProducto": rng.integers(1, NUM_PRODUCTOS_EN_LINEAS + 1, total),
        "Cantidad": cantidades(rng, total),
    })
    return pedidos, lineas_pedido


def _inserts(tabla: str, datos: pd.DataFrame, formato) -> list[str]:
    """INSERT de varias filas, de `FILAS_POR_INSERT` en `FILAS_POR_INSERT`, como la exportación."""
    columnas = ", ".join(datos.columns)
    filas = [formato(f) for f in datos.itertuples(index=False)]
    bloques = []
    for i in range(0, len(filas), FILAS_POR_INSERT):
        trozo = filas[i:i + FILAS_POR_INSERT]
        bloques.append(f"INSERT INTO {tabla} ({columnas}) VALUES\n" + ",\n".join(trozo) + ";\n")
    return bloques


def generar_sql(destino: str | Path = SQL_GRANDE, origen: str | Path = ROOT / DEFAULT_SQL,
                num_pedidos: int = NUM_PEDIDOS, lineas: int = LINEAS_POR_PEDIDO,
                semilla: int = SEMILLA) -> Path:
    """Escribe la BBDD grande: la de los profes hasta los pedidos, y después los pedidos nuevos."""
    texto = Path(origen).read_text(encoding="utf-8")
    cabecera = texto[:texto.index(INICIO_PEDIDOS)]  # tablas y catálogos de los profes, sin tocar
    final = texto[texto.rindex(FINAL):]
    pedidos, lineas_pedido = pedidos_y_lineas(num_pedidos, lineas, semilla)

    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    abrir = gzip.open if destino.suffix == ".gz" else open
    with abrir(destino, "wt", encoding="utf-8") as sql:
        sql.write(cabecera.replace("-- Exportación de BDIADelivery",
                                   f"-- BDIADelivery con {num_pedidos} pedidos (ia_delivery.bbdd_grande)\n"
                                   "-- Exportación de BDIADelivery", 1))
        sql.write(f"{INICIO_PEDIDOS}\n")
        sql.writelines(_inserts("Pedidos", pedidos, lambda f: f"({f[0]},'{f[1]}',{f[2]},{f[3]})"))
        sql.write("COMMIT;\n\n-- Datos de LineasPedido\n")
        sql.writelines(_inserts("LineasPedido", lineas_pedido, lambda f: f"({f[0]},{f[1]},{f[2]},{f[3]})"))
        sql.write(final)
    return destino


def construir_pedidos(sql: str | Path = SQL_GRANDE) -> pd.DataFrame:
    """La tabla Gold de pedidos de la BBDD grande; sin km por carretera, `CarreteraKm` es la línea recta."""
    tablas = parse_sql_dump(sql)
    sin_carretera = pd.DataFrame(index=["Mataró"], columns=pd.Index([], dtype=int), dtype=float)
    pedidos = pedidos_gold(tablas, sin_carretera)
    return pedidos.assign(CarreteraKm=pedidos["DistanciaKm"])


def calcular_planes(pedidos: pd.DataFrame, tiempo_s: int = TIEMPO_PLANES_S) -> pd.DataFrame:
    """Planes de los valores por defecto del simulador para cada espera, como `planes.calcular_planes`."""
    tablas = []
    for espera in ESPERAS_H:
        plan = resolver(pedidos, CAPACIDAD_POR_DEFECTO, velocidad_kmh=VELOCIDAD_KMH, coste_km=COSTE_KM,
                        tiempo_s=tiempo_s, espera_max_horas=espera)
        print(f"Espera {espera} h: {plan.num_camiones} camiones, {plan.num_viajes} viajes, "
              f"{plan.km_totales:,.0f} km, {len(plan.pedidos_sin_servir)} sin servir", flush=True)
        tablas.append(plan_a_tabla(plan, clave(CAPACIDAD_POR_DEFECTO, VELOCIDAD_KMH, COSTE_KM, espera)))
    return pd.concat(tablas, ignore_index=True)


def main(argv: list[str]) -> None:
    """Genera la BBDD grande y, si no se pide solo el SQL, sus pedidos Gold y sus planes."""
    print(f"Escrito {generar_sql()}", flush=True)
    if "--solo-sql" in argv:
        return
    pedidos = construir_pedidos()
    pedidos.to_parquet(PEDIDOS_GRANDE, index=False)
    print(f"Escrito {PEDIDOS_GRANDE} ({len(pedidos)} pedidos)", flush=True)
    calcular_planes(pedidos).to_parquet(PLANES_GRANDE, index=False)
    print(f"Escrito {PLANES_GRANDE}")


if __name__ == "__main__":
    main(sys.argv[1:])
