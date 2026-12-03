"""Trazado por carretera de cada viaje, para dibujarlo en el mapa del simulador.

Los km y las horas del plan ya salen de la matriz por carretera (`carreteras.py`). Aquí solo se
pide a OSRM la forma de la ruta: el camino más corto por la red de carreteras de OpenStreetMap
que pasa por Mataró, las paradas en orden y vuelve a Mataró. OSRM lo calcula con Contraction
Hierarchies, una versión acelerada de Dijkstra pensada para redes de carreteras enteras.

Se hace una consulta por viaje, varias a la vez. Si OSRM no responde, ese viaje se dibuja en línea
recta entre paradas: el mapa nunca se queda sin rutas y el plan no cambia.
"""

from __future__ import annotations

import json
import logging
import urllib.request
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor

OSRM_RUTA_URL = "https://router.project-osrm.org/route/v1/driving/"
HILOS = 4            # consultas a la vez: el servidor público de OSRM es compartido
TIMEOUT_S = 15       # por consulta
USER_AGENT = "IA-Delivery-Routes/1.0 (+https://github.com/marcfg2002/IA-Delivery-Routes)"
REFERER = "https://ia-delivery-routes.onrender.com/"
_LOGGER = logging.getLogger(__name__)

Punto = tuple[float, float]  # (lat, lon)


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


def trazado_ruta(paradas: Sequence[Punto], timeout_s: float = TIMEOUT_S) -> list[Punto] | None:
    """Puntos del camino por carretera que pasa por `paradas` en orden, o None si OSRM falla."""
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
    return decodificar_polyline(datos["routes"][0]["geometry"])


def trazados(viajes: Sequence[Sequence[Punto]], hilos: int = HILOS) -> list[list[Punto] | None]:
    """El trazado de cada viaje (mismo orden), con varias consultas a la vez."""
    with ThreadPoolExecutor(max_workers=hilos) as ejecutor:
        return list(ejecutor.map(trazado_ruta, viajes))
