"""Matriz de distancias en línea recta (Haversine) entre Mataró y los destinos de los pedidos."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ia_delivery.data import MATARO_LAT, MATARO_LON, haversine_km

ORIGEN_ETIQUETA = "Mataró"


def matriz_distancias(
    pedidos: pd.DataFrame,
    origen: tuple[float, float] = (MATARO_LAT, MATARO_LON),
) -> pd.DataFrame:
    """Matriz de distancias (km, línea recta) entre Mataró y los destinos de los pedidos.

    `pedidos` debe tener las columnas IdDestino, Latitud y Longitud (como la
    salida de `build_orders`). Los destinos repetidos se consideran una sola vez.

    Devuelve un DataFrame cuadrado (n+1) x (n+1), simétrico y con diagonal 0,
    indexado por ["Mataró", IdDestino_1, ..., IdDestino_n].
    """
    destinos = pedidos[["IdDestino", "Latitud", "Longitud"]].drop_duplicates("IdDestino")

    if destinos[["Latitud", "Longitud"]].isna().any().any():
        raise ValueError("Hay destinos sin coordenadas (Latitud/Longitud nulas).")

    lat = np.concatenate([[origen[0]], destinos["Latitud"].to_numpy(dtype=float)])
    lon = np.concatenate([[origen[1]], destinos["Longitud"].to_numpy(dtype=float)])

    # Broadcasting: (n+1, 1) contra (1, n+1) -> matriz (n+1, n+1)
    matriz = haversine_km(lat[:, None], lon[:, None], lat[None, :], lon[None, :])

    etiquetas = [ORIGEN_ETIQUETA, *destinos["IdDestino"].tolist()]
    return pd.DataFrame(matriz, index=etiquetas, columns=etiquetas)
