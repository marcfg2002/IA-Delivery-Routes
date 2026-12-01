"""Paleta del simulador (cadena de frío) y franjas de distancia a Mataró."""
from __future__ import annotations

import math
from enum import Enum

PETROLEO = "#12343B"     # texto
RUTA = "#0E7C86"         # color principal
HIELO = "#F3F6F7"        # fondo
LINEA = "#D5DEE0"        # bordes y líneas
CADUCIDAD = "#D99A00"    # solo para lo relacionado con caducidad
TEXTO_SUAVE = "#4E6A70"  # textos secundarios
FUENTE = "Public Sans"

# Correlaciones: de negativa (ladrillo) a positiva (petróleo) pasando por un neutro claro
CORRELACION_NEGATIVA = "#B4533A"
CORRELACION_NEUTRA = "#E4ECEE"
CORRELACION_POSITIVA = "#0B4F58"


class FranjaDistancia(Enum):
    """Distancia a Mataró, de cerca a lejos: del turquesa claro al petróleo."""

    CERCA = (250, "#7FD1D6", "menos de 250 km")
    MEDIA = (500, "#2FA7B0", "de 250 a 500 km")
    LEJOS = (750, "#0E7C86", "de 500 a 750 km")
    MUY_LEJOS = (math.inf, "#0B4F58", "más de 750 km")

    def __init__(self, limite_km: float, color: str, etiqueta: str):
        self.limite_km = limite_km
        self.color = color
        self.etiqueta = etiqueta

    @classmethod
    def de(cls, km: float) -> "FranjaDistancia":
        """Franja a la que pertenece una distancia en km."""
        return next(franja for franja in cls if km < franja.limite_km)
