"""Lectura y validación de pedidos aportados en CSV."""
from __future__ import annotations

from io import BytesIO, StringIO

import numpy as np
import pandas as pd

from ia_delivery.optimizador import _validar_pedidos

COLUMNAS_CSV_NECESARIAS = ("IdPedido", "IdDestino", "Unidades", "Latitud", "Longitud")
COLUMNAS_NUMERICAS = (*COLUMNAS_CSV_NECESARIAS, "MargenJITDias")


def convertir_csv_pedidos(contenido: bytes | str) -> pd.DataFrame:
    """Convierte el CSV de pedidos a las columnas que usa el simulador."""
    try:
        origen = BytesIO(contenido) if isinstance(contenido, bytes) else StringIO(contenido)
        pedidos = pd.read_csv(origen)
    except (UnicodeDecodeError, pd.errors.EmptyDataError, pd.errors.ParserError) as error:
        raise ValueError("No se pudo leer el CSV. Comprueba que sea un archivo CSV válido.") from error

    if pedidos.empty:
        raise ValueError("El CSV no contiene pedidos.")

    faltan = [columna for columna in COLUMNAS_CSV_NECESARIAS if columna not in pedidos.columns]
    if "MargenJITDias" not in pedidos.columns:
        if "CaducidadMinDias" in pedidos.columns:
            pedidos["MargenJITDias"] = pedidos["CaducidadMinDias"]
        else:
            faltan.append("MargenJITDias (o CaducidadMinDias)")
    if faltan:
        raise ValueError(f"Faltan columnas necesarias: {', '.join(faltan)}.")

    for columna in COLUMNAS_NUMERICAS:
        valores = pd.to_numeric(pedidos[columna], errors="coerce")
        if valores.isna().any() or not np.isfinite(valores).all():
            raise ValueError(f"El campo {columna} contiene valores vacíos o no numéricos.")
        pedidos[columna] = valores

    for columna in ("IdPedido", "IdDestino", "Unidades"):
        if not pedidos[columna].mod(1).eq(0).all():
            raise ValueError(f"El campo {columna} tiene que contener números enteros.")
        pedidos[columna] = pedidos[columna].astype("int64")

    if (pedidos[["IdPedido", "IdDestino"]] < 0).any().any():
        raise ValueError("Los identificadores de pedido y destino no pueden ser negativos.")
    if (pedidos["Unidades"] < 0).any():
        raise ValueError("Las unidades de un pedido no pueden ser negativas.")
    if (pedidos["MargenJITDias"] < 0).any():
        raise ValueError("Los días de margen no pueden ser negativos.")

    if not pedidos["Latitud"].between(35, 44.5).all() or not pedidos["Longitud"].between(-10, 5).all():
        raise ValueError("Las coordenadas deben estar en la península: latitud 35–44,5 y longitud -10–5.")

    if "FechaListo" in pedidos.columns:
        fechas = pd.to_datetime(pedidos["FechaListo"], errors="coerce")
        if fechas.isna().any():
            raise ValueError("FechaListo contiene valores vacíos o fechas no válidas.")
        pedidos["FechaListo"] = fechas
    else:
        pedidos["FechaListo"] = pd.Timestamp.now().normalize()

    if "Provincia" not in pedidos.columns:
        pedidos["Provincia"] = "—"
    else:
        provincias = pedidos["Provincia"].astype("string").str.strip()
        if provincias.isna().any() or provincias.eq("").any():
            raise ValueError("Provincia contiene valores vacíos.")
        pedidos["Provincia"] = provincias

    pedidos["FechaPedido"] = pedidos["FechaListo"]
    _validar_pedidos(pedidos)
    return pedidos
