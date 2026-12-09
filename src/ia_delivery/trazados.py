"""Trazado por carretera de cada viaje, para dibujarlo en el mapa del simulador.

Los km y las horas del plan ya salen de la matriz por carretera (`carreteras.py`). Aquí solo se
pide a OSRM la forma de la ruta: el camino más corto por la red de carreteras de OpenStreetMap
que pasa por Mataró, las paradas en orden y vuelve a Mataró. OSRM lo calcula con Contraction
Hierarchies, una versión acelerada de Dijkstra pensada para redes de carreteras enteras.

Para no depender de internet al usar el simulador (en Render el servidor público de OSRM no siempre
responde), los tramos se descargan una sola vez y se guardan en data/processed/tramos_carretera.csv:
de Mataró a cada destino y entre destinos a menos de TRAMOS_MAX_KM km por carretera. Un viaje se
dibuja juntando sus tramos. Si falta alguno, se pide a OSRM en ese momento y, si no responde, ese
tramo va en línea recta: el mapa nunca se queda sin rutas y el plan no cambia.

Uso:
    python -m ia_delivery.trazados      # descarga los tramos que falten (la primera vez, unos 20 minutos)
"""

from __future__ import annotations

import json
import logging
import time
import urllib.request
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pandas solo se carga al usar los tramos guardados
    import pandas as pd

OSRM_RUTA_URL = "https://router.project-osrm.org/route/v1/driving/"
HILOS = 4            # consultas a la vez: el servidor público de OSRM es compartido
TIMEOUT_S = 15       # por consulta
USER_AGENT = "IA-Delivery-Routes/1.0 (+https://github.com/marcfg2002/IA-Delivery-Routes)"
REFERER = "https://ia-delivery-routes.onrender.com/"
_LOGGER = logging.getLogger(__name__)

TRAMOS_MAX_KM = 500  # tramos entre destinos que se guardan (los de Mataró, todos)
CSV_TRAMOS = Path(__file__).resolve().parents[2] / "data" / "processed" / "tramos_carretera.csv"

Punto = tuple[float, float]  # (lat, lon)
Etiqueta = str | int         # «Mataró» o IdDestino, como en la matriz por carretera


def decodificar_polyline(texto: str, precision: int = 5) -> list[Punto]:
    """Descodifica el formato «encoded polyline» de Google, que es el que devuelve OSRM."""
    puntos, lat, lon, i = [], 0, 0, 0
    factor = 10 ** precision
    while i < len(texto):
        valores = []
        for _ in range(2):
            resultado, desplazamiento = 0, 0
            while True:
                byte = ord(texto[i]) - 63
                i += 1
                resultado |= (byte & 0x1F) << desplazamiento
                desplazamiento += 5
                if byte < 0x20:
                    break
            valores.append(~(resultado >> 1) if resultado & 1 else resultado >> 1)
        lat += valores[0]
        lon += valores[1]
        puntos.append((lat / factor, lon / factor))
    return puntos


def _pedir_geometria(paradas: Sequence[Punto], timeout_s: float = TIMEOUT_S) -> str | None:
    """Geometría de OSRM («encoded polyline») del camino por `paradas`, o None si falla."""
    if len(paradas) < 2:
        return None
    coords = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in paradas)
    url = f"{OSRM_RUTA_URL}{coords}?overview=simplified&geometries=polyline"
    solicitud = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Referer": REFERER},
    )
    try:
        with urllib.request.urlopen(solicitud, timeout=timeout_s) as respuesta:
            datos = json.load(respuesta)
    except (OSError, json.JSONDecodeError) as error:
        _LOGGER.warning("Falló la petición a OSRM (%s): %s", type(error).__name__, error)
        return None

    if datos.get("code") != "Ok" or not datos.get("routes"):
        _LOGGER.warning("OSRM no devolvió una ruta (código: %s)", datos.get("code"))
        return None
    return datos["routes"][0]["geometry"]


def trazado_ruta(paradas: Sequence[Punto], timeout_s: float = TIMEOUT_S) -> list[Punto] | None:
    """Puntos del camino por carretera que pasa por `paradas` en orden, o None si OSRM falla."""
    geometria = _pedir_geometria(paradas, timeout_s)
    return None if geometria is None else decodificar_polyline(geometria)


def trazados(viajes: Sequence[Sequence[Punto]], hilos: int = HILOS) -> list[list[Punto] | None]:
    """El trazado de cada viaje (mismo orden), con varias consultas a la vez."""
    with ThreadPoolExecutor(max_workers=hilos) as ejecutor:
        return list(ejecutor.map(trazado_ruta, viajes))


# --- Tramos guardados ---------------------------------------------------------------------------

def tramos_a_descargar(km: pd.DataFrame, max_km: float = TRAMOS_MAX_KM) -> list[tuple[Etiqueta, Etiqueta]]:
    """Parejas (sin orden) a guardar: Mataró con cada destino y destinos a menos de max_km."""
    etiquetas = list(km.index)
    origen, destinos = etiquetas[0], etiquetas[1:]
    parejas = [(origen, d) for d in destinos]
    for i, a in enumerate(destinos):
        for b in destinos[i + 1:]:
            if min(km.at[a, b], km.at[b, a]) <= max_km:
                parejas.append((a, b))
    return parejas


def descargar_tramos(posiciones: dict[Etiqueta, Punto], parejas, hilos: int = 3,
                     pausa_s: float = 0.2) -> pd.DataFrame:
    """Geometría de cada pareja (a -> b). Las que fallan se quedan sin geometría (vacío)."""
    import pandas as pd

    def una(pareja):
        """Geometría de una pareja de puntos, o vacía si OSRM no responde."""
        a, b = pareja
        geometria = _pedir_geometria([posiciones[a], posiciones[b]])
        time.sleep(pausa_s)  # el servidor de OSRM es compartido
        return {"Desde": str(a), "Hasta": str(b), "Geometria": geometria or ""}

    with ThreadPoolExecutor(max_workers=hilos) as ejecutor:
        return pd.DataFrame(list(ejecutor.map(una, parejas)))


def indice_tramos(tabla: pd.DataFrame) -> dict[tuple[str, str], str]:
    """{(desde, hasta): geometría} con las etiquetas como texto, solo las que tienen geometría."""
    tabla = tabla[tabla["Geometria"].fillna("") != ""]
    return {(str(a), str(b)): g for a, b, g in zip(tabla["Desde"], tabla["Hasta"], tabla["Geometria"], strict=False)}


def trazado_viaje(etiquetas: Sequence[Etiqueta], paradas: Sequence[Punto],
                  tramos: dict[tuple[str, str], str], en_vivo: bool = True) -> tuple[list[Punto], int]:
    """Camino de un viaje juntando sus tramos guardados.

    Un tramo guardado sirve en los dos sentidos (se da la vuelta). Si falta, se pide a OSRM
    (si en_vivo) y, si tampoco, va en línea recta. Devuelve los puntos y cuántos tramos fueron
    en línea recta.
    """
    puntos: list[Punto] = [paradas[0]]
    rectos = 0
    pares = zip(zip(etiquetas, etiquetas[1:], strict=False), zip(paradas, paradas[1:], strict=False), strict=True)
    for (a, b), (pa, pb) in pares:
        if str(a) == str(b):
            continue
        geometria = tramos.get((str(a), str(b)))
        tramo = decodificar_polyline(geometria) if geometria else None
        if tramo is None and (str(b), str(a)) in tramos:
            tramo = decodificar_polyline(tramos[(str(b), str(a))])[::-1]
        if tramo is None and en_vivo:
            tramo = trazado_ruta([pa, pb])
        if tramo is None:
            tramo, rectos = [pa, pb], rectos + 1
        puntos.extend(tramo[1:] if puntos and tramo and tramo[0] == puntos[-1] else tramo)
    return puntos, rectos


def main() -> None:
    """Descarga solo los tramos que faltan y los guarda en data/processed/tramos_carretera.csv."""
    import pandas as pd

    from ia_delivery.carreteras import cargar_matriz_carretera
    from ia_delivery.carreteras import puntos as puntos_matriz
    from ia_delivery.data import build_orders, load_tables

    km, _ = cargar_matriz_carretera()
    pts = puntos_matriz(build_orders(load_tables()))
    posiciones = {e: (float(la), float(lo))
                  for e, la, lo in zip(pts["IdDestino"], pts["Latitud"], pts["Longitud"], strict=True)}
    previos = (pd.read_csv(CSV_TRAMOS, dtype=str, keep_default_na=False) if CSV_TRAMOS.exists()
               else pd.DataFrame(columns=["Desde", "Hasta", "Geometria"]))
    ya = set(indice_tramos(previos))
    parejas = [(a, b) for a, b in tramos_a_descargar(km) if (str(a), str(b)) not in ya]
    print(f"Descargando {len(parejas)} tramos de OSRM ({len(ya)} ya guardados)...", flush=True)
    tabla = pd.concat([previos[previos["Geometria"] != ""], descargar_tramos(posiciones, parejas)],
                      ignore_index=True)
    fallidos = tabla[tabla["Geometria"] == ""]
    if len(fallidos):  # segundo intento, más despacio
        print(f"Reintentando {len(fallidos)}...", flush=True)
        parejas = list(zip(fallidos["Desde"].map(_etiqueta), fallidos["Hasta"].map(_etiqueta), strict=True))
        otra = descargar_tramos(posiciones, parejas,
                                hilos=1, pausa_s=1.0)
        tabla = pd.concat([tabla[tabla["Geometria"] != ""], otra], ignore_index=True)
    tabla.to_csv(CSV_TRAMOS, index=False)
    print(f"Guardado {CSV_TRAMOS.name}: {int((tabla['Geometria'] != '').sum())} de {len(tabla)} con geometría")


def _etiqueta(texto: str) -> Etiqueta:
    """«Mataró» se queda como texto; los destinos pasan a número."""
    return texto if not texto.isdigit() else int(texto)


if __name__ == "__main__":
    main()
