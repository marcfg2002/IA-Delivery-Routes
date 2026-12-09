"""
Precio del gasóleo a tiempo real, para que el coste por km siga al precio de hoy.

Fuente: el servicio REST del Geoportal de Gasolineras del Ministerio para la Transición Ecológica
(datos abiertos, sin registro). Da el precio de cada gasolinera de España; nos quedamos con la
mediana del gasóleo A (el de los camiones), que no se mueve por unas pocas gasolineras muy caras
o muy baratas.

Coste por km = otros costes por km + consumo (L/km) × precio del gasóleo (€/L)

  - Otros costes (conductor, dietas, peajes, mantenimiento, seguros, amortización…): según el
    Observatorio de Costes del Transporte de Mercancías por Carretera (Ministerio de Transportes),
    en enero de 2025 un camión articulado de carga general costaba 1,55 €/km cargado y el
    combustible era el 29,7 % → el resto, unos 1,09 €/km.
  - Consumo: 33 L/100 km, un valor típico de un camión articulado; se puede cambiar en el simulador.

Si el servicio no responde (pasa a veces, y Render puede no llegar), se usa el último precio
guardado en la capa Gold (`python -m ia_delivery.combustible` lo actualiza) y se dice de qué día es.
"""
from __future__ import annotations

import json
import statistics
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path

from ia_delivery.gold import GOLD_DIR

URL_GASOLEO_A = ("https://energia.serviciosmin.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/"
                 "EstacionesTerrestres/FiltroProducto/4")  # 4 = Gasóleo A habitual
ARCHIVO_GASOLEO = "gasoleo.json"
TIMEOUT_S = 20

CONSUMO_L_100KM = 33.0
OTROS_COSTES_KM = 1.09  # €/km sin el combustible (Observatorio de Costes, enero 2025)


@dataclass(frozen=True)
class PrecioGasoleo:
    """Precio del gasóleo A: mediana en €/L, fecha del Ministerio y de dónde sale."""
    eur_litro: float      # mediana de todas las gasolineras
    fecha: str            # la que da el Ministerio, «07/12/2026 3:27:01»
    gasolineras: int
    en_directo: bool = False  # False si es el último guardado


def coste_km(precio_eur_litro: float, consumo_l_100km: float = CONSUMO_L_100KM,
             otros_eur_km: float = OTROS_COSTES_KM) -> float:
    """€/km del camión con el precio de gasóleo dado."""
    if precio_eur_litro <= 0 or consumo_l_100km < 0 or otros_eur_km < 0:
        raise ValueError("El precio tiene que ser mayor que 0, y el consumo y los otros costes, no negativos.")
    return otros_eur_km + consumo_l_100km / 100 * precio_eur_litro


def _numero(texto: str) -> float | None:
    """«1,649» → 1.649; vacío → None (la gasolinera no vende ese producto)."""
    texto = (texto or "").strip().replace(",", ".")
    return float(texto) if texto else None


def precio_de_respuesta(datos: dict) -> PrecioGasoleo:
    """Mediana del gasóleo A a partir del JSON del Ministerio."""
    if datos.get("ResultadoConsulta") != "OK":
        raise ValueError(f"El Ministerio responde: {datos.get('ResultadoConsulta')}")
    precios = [p for p in (_numero(e.get("PrecioProducto", "")) for e in datos["ListaEESSPrecio"]) if p]
    if not precios:
        raise ValueError("La respuesta no trae precios de gasóleo A.")
    return PrecioGasoleo(round(statistics.median(precios), 3), datos.get("Fecha", ""), len(precios), True)


def descargar_precio(timeout_s: float = TIMEOUT_S) -> PrecioGasoleo:
    """Precio de hoy pedido al Ministerio (lanza una excepción si no responde)."""
    solicitud = urllib.request.Request(URL_GASOLEO_A, headers={
        "Accept": "application/json", "User-Agent": "IA-Delivery-Routes (proyecto de clase)"})
    with urllib.request.urlopen(solicitud, timeout=timeout_s) as respuesta:
        return precio_de_respuesta(json.loads(respuesta.read().decode("utf-8-sig")))


def guardar_precio(precio: PrecioGasoleo, gold_dir: str | Path = GOLD_DIR) -> Path:
    """Guarda el precio en la capa Gold para usarlo si el Ministerio no responde."""
    ruta = Path(gold_dir) / ARCHIVO_GASOLEO
    datos = asdict(precio) | {"en_directo": False}
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return ruta


def leer_precio_guardado(gold_dir: str | Path = GOLD_DIR) -> PrecioGasoleo:
    """Último precio guardado en la capa Gold."""
    datos = json.loads((Path(gold_dir) / ARCHIVO_GASOLEO).read_text(encoding="utf-8"))
    return PrecioGasoleo(**(datos | {"en_directo": False}))


def precio_gasoleo(gold_dir: str | Path = GOLD_DIR, timeout_s: float = TIMEOUT_S) -> PrecioGasoleo:
    """El precio de hoy si el Ministerio responde; si no, el último guardado."""
    try:
        return descargar_precio(timeout_s)
    except Exception:  # sin red, servicio caído (503), respuesta rara…: el guardado
        return leer_precio_guardado(gold_dir)


def main() -> None:
    """Descarga el precio de hoy, lo guarda y enseña el coste por km que sale."""
    precio = descargar_precio()
    ruta = guardar_precio(precio)
    print(f"Gasóleo A: {precio.eur_litro:.3f} €/L (mediana de {precio.gasolineras} gasolineras, "
          f"{precio.fecha}) → {coste_km(precio.eur_litro):.2f} €/km. Guardado en {ruta}")


if __name__ == "__main__":
    main()
