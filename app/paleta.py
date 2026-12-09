"""Paleta del simulador (cadena de frío) y franjas de distancia a Mataró."""
from __future__ import annotations

import math
from enum import Enum

from idiomas import t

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

    CERCA = (250, "#7FD1D6", "franja.cerca")
    MEDIA = (500, "#2FA7B0", "franja.media")
    LEJOS = (750, "#0E7C86", "franja.lejos")
    MUY_LEJOS = (math.inf, "#0B4F58", "franja.muy_lejos")

    def __init__(self, limite_km: float, color: str, clave: str):
        """Guarda el límite en km, el color y la clave del texto de la franja."""
        self.limite_km = limite_km
        self.color = color
        self.clave = clave  # clave del texto en idiomas.py

    @property
    def etiqueta(self) -> str:
        """Texto de la franja en el idioma activo."""
        return t(self.clave)

    @classmethod
    def de(cls, km: float) -> FranjaDistancia:
        """Franja a la que pertenece una distancia en km."""
        return next(franja for franja in cls if km < franja.limite_km)
