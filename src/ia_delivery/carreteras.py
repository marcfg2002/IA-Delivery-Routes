"""Distancias y tiempos reales por carretera entre Mataró y los destinos.

No guardamos el mapa de carreteras de España: eso ya lo tiene OSRM, que es un
motor de rutas libre construido sobre OpenStreetMap. Le pasamos las coordenadas
de Mataró y de los destinos y nos devuelve, para cada pareja de puntos, los
kilómetros y los segundos que se tarda por carretera.

El servidor público de OSRM acepta como mucho 100 puntos por consulta, así que
partimos los puntos en bloques y hacemos una consulta por cada pareja de
bloques. El resultado se guarda en CSV para no depender de internet ni volver a
llamar al servidor cada vez que se arranca el simulador o el optimizador.

Uso:
    python -m ia_delivery.carreteras        # vuelve a descargar y guarda los CSV
"""

from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from ia_delivery.data import MATARO_LAT, MATARO_LON, build_orders, load_tables
from ia_delivery.distancias import ORIGEN_ETIQUETA

OSRM_URL = "https://router.project-osrm.org/table/v1/driving/"
TAM_BLOQUE = 50  # dos bloques juntos = 100 puntos, el máximo del servidor público

CARPETA = Path(__file__).resolve().parents[2] / "data" / "processed"
CSV_KM = CARPETA / "matriz_carretera_km.csv"
CSV_MIN = CARPETA / "matriz_carretera_min.csv"


def puntos(pedidos: pd.DataFrame) -> pd.DataFrame:
    """Mataró más los destinos únicos de los pedidos, en el orden de la matriz."""
    destinos = (
        pedidos[["IdDestino", "Latitud", "Longitud"]]
        .drop_duplicates("IdDestino")
        .sort_values("IdDestino")
    )
    origen = pd.DataFrame(
        {"IdDestino": [ORIGEN_ETIQUETA], "Latitud": [MATARO_LAT], "Longitud": [MATARO_LON]}
    )
    return pd.concat([origen, destinos], ignore_index=True)


def _consulta(coords: list[tuple[float, float]], fuentes: list[int], destinos: list[int]) -> dict:
    """Una llamada al servicio `table` de OSRM. coords va en (lat, lon)."""
    texto = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in coords)
    url = (
        f"{OSRM_URL}{texto}?annotations=distance,duration"
        f"&sources={';'.join(map(str, fuentes))}"
        f"&destinations={';'.join(map(str, destinos))}"
    )
    for intento in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                datos = json.load(r)
            if datos.get("code") == "Ok":
                return datos
            raise RuntimeError(datos.get("message", datos.get("code")))
        except Exception:
            if intento == 2:
                raise
            time.sleep(3)
    raise RuntimeError("OSRM no respondió")


def descargar_matrices(pts: pd.DataFrame, pausa: float = 1.0) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Devuelve (km, minutos) por carretera entre todos los puntos de `pts`."""
    coords = list(zip(pts["Latitud"].astype(float), pts["Longitud"].astype(float), strict=False))
    n = len(coords)
    km = np.full((n, n), np.nan)
    minutos = np.full((n, n), np.nan)
    bloques = [list(range(i, min(i + TAM_BLOQUE, n))) for i in range(0, n, TAM_BLOQUE)]

    for bi in bloques:
        for bj in bloques:
            juntos = sorted(set(bi) | set(bj))
            pos = {g: k for k, g in enumerate(juntos)}
            datos = _consulta(
                [coords[g] for g in juntos], [pos[g] for g in bi], [pos[g] for g in bj]
            )
            km[np.ix_(bi, bj)] = np.array(datos["distances"], dtype=float) / 1000
            minutos[np.ix_(bi, bj)] = np.array(datos["durations"], dtype=float) / 60
            time.sleep(pausa)

    if np.isnan(km).any():
        raise ValueError("OSRM no encontró ruta para algún par de puntos.")
    np.fill_diagonal(km, 0)
    np.fill_diagonal(minutos, 0)
    etiquetas = pts["IdDestino"].tolist()
    return (
        pd.DataFrame(km.round(2), index=etiquetas, columns=etiquetas),
        pd.DataFrame(minutos.round(1), index=etiquetas, columns=etiquetas),
    )


def _leer(path: Path) -> pd.DataFrame:
    """Lee una matriz guardada con Mataró como texto y los destinos como números."""
    m = pd.read_csv(path, index_col=0)
    def convertir(e):
        """«Mataró» se queda como texto; los destinos pasan a número."""
        return e if e == ORIGEN_ETIQUETA else int(e)

    m.index = [convertir(e) for e in m.index.astype(str)]
    m.columns = [convertir(e) for e in m.columns.astype(str)]
    return m


def cargar_matriz_carretera() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Lee las matrices guardadas: (km, minutos). Índice: "Mataró", IdDestino..."""
    if not CSV_KM.exists() or not CSV_MIN.exists():
        raise FileNotFoundError(
            "Faltan las matrices por carretera. Genéralas con: python -m ia_delivery.carreteras"
        )
    return _leer(CSV_KM), _leer(CSV_MIN)


def main() -> None:
    """Descarga de OSRM las matrices de km y minutos por carretera y las guarda en CSV."""
    pts = puntos(build_orders(load_tables()))
    print(f"Consultando OSRM para {len(pts)} puntos...")
    km, minutos = descargar_matrices(pts)
    CARPETA.mkdir(parents=True, exist_ok=True)
    km.to_csv(CSV_KM)
    minutos.to_csv(CSV_MIN)
    print(f"Guardado {CSV_KM.name} y {CSV_MIN.name} ({km.shape[0]}x{km.shape[1]})")


if __name__ == "__main__":
    main()
