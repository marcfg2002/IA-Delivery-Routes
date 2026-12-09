"""
Diagramas del sistema para la memoria, dibujados con matplotlib con los colores del simulador.

    python tools/diagramas.py

Escribe en docs/img/diagramas/:
    flujo_datos.png    de dónde salen los datos y por dónde pasan hasta el simulador
    componentes.png    módulos de Python y qué usa cada uno
    secuencia.png      qué pasa al pulsar «Calcular rutas»
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

CARPETA = Path(__file__).resolve().parents[1] / "docs" / "img" / "diagramas"

PETROLEO = "#12343B"
RUTA = "#0E7C86"
HIELO = "#F3F6F7"
LINEA = "#D5DEE0"
SUAVE = "#4E6A70"
CLARO = "#DDF1F2"
AMBAR = "#D99A00"
AMBAR_CLARO = "#FBF1D9"

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})


def _lienzo(ancho: float, alto: float):
    """Figura sin ejes con coordenadas en unidades de dibujo (0..ancho, 0..alto)."""
    fig, ax = plt.subplots(figsize=(ancho, alto))
    ax.set_xlim(0, ancho)
    ax.set_ylim(0, alto)
    ax.axis("off")
    fig.patch.set_facecolor("white")
    return fig, ax


def _caja(ax, x, y, w, h, titulo, texto="", fondo=CLARO, borde=RUTA, color_titulo=PETROLEO, tam=10.5):
    """Caja redondeada con un título en negrita y, debajo, un texto más pequeño. (x, y) es el centro."""
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                facecolor=fondo, edgecolor=borde, linewidth=1.6))
    if texto:
        ax.text(x, y + h * 0.18, titulo, ha="center", va="center", fontsize=tam, fontweight="bold",
                color=color_titulo)
        ax.text(x, y - h * 0.2, texto, ha="center", va="center", fontsize=tam - 2.3, color=SUAVE,
                linespacing=1.3)
    else:
        ax.text(x, y, titulo, ha="center", va="center", fontsize=tam, fontweight="bold", color=color_titulo)


def _flecha(ax, a, b, texto="", color=RUTA, estilo="-|>", discontinua=False, curva=0.0, lado=0.14, tam=8.3):
    """Flecha de a a b con una etiqueta en el medio."""
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle=estilo, mutation_scale=14, color=color, linewidth=1.5,
                                 linestyle=(0, (4, 3)) if discontinua else "-",
                                 connectionstyle=f"arc3,rad={curva}", shrinkA=2, shrinkB=2))
    if texto:
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        ax.text(mx, my + lado, texto, ha="center", va="bottom", fontsize=tam, color=SUAVE,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.2})


def _titulo(ax, x, y, texto, sub=""):
    """Título del diagrama arriba a la izquierda."""
    ax.text(x, y, texto, ha="left", va="top", fontsize=15, fontweight="bold", color=PETROLEO)
    if sub:
        ax.text(x, y - 0.42, sub, ha="left", va="top", fontsize=9.5, color=SUAVE)


def _guardar(fig, nombre: str) -> Path:
    """Guarda el PNG en docs/img/diagramas y cierra la figura."""
    CARPETA.mkdir(parents=True, exist_ok=True)
    ruta = CARPETA / nombre
    fig.savefig(ruta, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return ruta


def flujo_datos() -> Path:
    """Bronze → Silver → Gold → optimizador → simulador, con las fuentes externas."""
    fig, ax = _lienzo(15, 6.4)
    _titulo(ax, 0.3, 6.25, "Flujo de datos",
            "De la base de datos que nos dan al simulador. "
            "Cada paso es un comando y deja sus archivos en el repositorio.")

    fila = 4.05
    pasos = [
        (1.45, "Bronze", "data/raw\nscript SQL original\n(no se modifica)", HIELO, SUAVE),
        (4.35, "Silver", "data/processed · sql_loader.py\nuna tabla por CSV\n+ matrices y tramos", CLARO, RUTA),
        (7.25, "Gold", "data/gold · gold.py\npedidos con sus variables,\ncalidad, planes, gasóleo", CLARO, RUTA),
        (10.15, "Optimizador", "optimizador.py\nOR-Tools + CP-SAT\nrutas y flota mínima", "white", PETROLEO),
        (13.2, "Simulador", "app/ (Streamlit)\npublicado en Render\nmapa, rutas, análisis", PETROLEO, PETROLEO),
    ]
    for x, titulo, texto, fondo, borde in pasos:
        oscuro = fondo == PETROLEO
        _caja(ax, x, fila, 2.6, 1.75, titulo, texto, fondo=fondo, borde=borde,
              color_titulo="white" if oscuro else PETROLEO, tam=10.5)
        if oscuro:
            ax.texts[-1].set_color("#C9E3E5")
    for (x1, *_), (x2, *_) in zip(pasos[:-1], pasos[1:], strict=True):
        _flecha(ax, (x1 + 1.32, fila), (x2 - 1.32, fila))

    # Fuentes externas (se consultan una vez y se guardan)
    _caja(ax, 4.35, 1.55, 2.6, 1.2, "OSRM", "km, minutos y tramos\npor carretera", fondo=AMBAR_CLARO, borde=AMBAR)
    _caja(ax, 7.25, 1.55, 2.6, 1.2, "Ministerio", "precio del gasóleo A\n(cada hora)", fondo=AMBAR_CLARO,
          borde=AMBAR)
    _caja(ax, 10.15, 1.55, 2.5, 1.2, "Generador", "100 escenarios\n70 / 15 / 15", fondo=HIELO, borde=SUAVE)
    _flecha(ax, (4.35, 2.17), (4.35, fila - 0.9), "carreteras.py · trazados.py", color=AMBAR, discontinua=True,
            lado=-0.05)
    _flecha(ax, (7.25, 2.17), (7.25, fila - 0.9), "combustible.py", color=AMBAR, discontinua=True, lado=-0.05)
    _flecha(ax, (10.15, 2.17), (10.15, fila - 0.9), "comparativa y pruebas", color=SUAVE, discontinua=True,
            lado=-0.05)
    _caja(ax, 13.2, 1.55, 2.5, 1.2, "CSV del usuario", "otros pedidos\n(opcional)", fondo=HIELO, borde=SUAVE)
    _flecha(ax, (13.2, 2.17), (13.2, fila - 0.9), "pedidos_csv.py", color=SUAVE, discontinua=True, lado=-0.05)

    ax.text(0.3, 0.25, "— datos del repositorio      - - - fuentes externas o entradas opcionales", fontsize=8.5,
            color=SUAVE)
    return _guardar(fig, "flujo_datos.png")


def componentes() -> Path:
    """Módulos de Python agrupados por capa y qué módulo usa a cuál."""
    fig, ax = _lienzo(15, 9.4)
    _titulo(ax, 0.3, 9.25, "Componentes",
            "Módulos de Python del proyecto. Cada flecha indica «usa»: "
            "la interfaz solo habla con la lógica, nunca con el SQL.")

    def grupo(y, h, nombre, color):
        """Rectángulo de fondo que agrupa los módulos de una capa."""
        ax.add_patch(FancyBboxPatch((0.15, y), 14.7, h, boxstyle="round,pad=0.02,rounding_size=0.18",
                                    facecolor="white", edgecolor=color, linewidth=1.2, linestyle=(0, (5, 3))))
        ax.text(14.7, y + h - 0.1, nombre, fontsize=9.5, fontweight="bold", color=color, va="top", ha="right")

    grupo(5.75, 2.75, "Interfaz · app/", PETROLEO)
    grupo(1.95, 3.45, "Lógica · src/ia_delivery/", RUTA)
    grupo(0.05, 1.6, "Datos y servicios externos", SUAVE)

    w, h = 1.95, 0.72
    cols = [1.2, 3.3, 5.4, 7.5, 9.6, 11.7, 13.8]
    _caja(ax, 7.5, 7.85, 2.2, 0.62, "app.py", fondo=PETROLEO, borde=PETROLEO, color_titulo="white", tam=9.5)
    interfaz = {"barra_lateral.py": 1.2, "datos.py": 4.35, "cabecera.py": 7.05, "mapa.py": 9.6,
                "pestanas.py\ngraficos.py": 11.7, "idiomas.py": 13.8}
    yi = 6.35
    for nombre, x in interfaz.items():
        _caja(ax, x, yi, w, h + (0.2 if "\n" in nombre else 0), nombre, fondo=HIELO, borde=PETROLEO, tam=9)
        _flecha(ax, (7.5, 7.53), (x, yi + 0.4 + (0.1 if "\n" in nombre else 0)), color=PETROLEO)

    y1, y2 = 4.6, 2.75
    fila1 = ["pedidos_csv.py", "planes.py", "optimizador.py", "combustible.py", "trazados.py",
             "analisis.py\ncalidad.py", "comparativa.py"]
    for nombre, x in zip(fila1, cols, strict=True):
        _caja(ax, x, y1, w, h + (0.2 if "\n" in nombre else 0), nombre, fondo=CLARO, borde=RUTA, tam=9)
    fila2 = {"gold.py": 2.25, "viajes.py": 5.4, "generador.py": 13.8}
    for nombre, x in fila2.items():
        _caja(ax, x, y2, w, h, nombre, fondo=CLARO, borde=RUTA, tam=9)

    externos = {"script SQL": 1.2, "capa Gold (Parquet)": 3.3, "Ministerio (gasóleo)": 7.5,
                "OSRM (carreteras)": 9.6}
    for nombre, x in externos.items():
        fuera = "OSRM" in nombre or "Minis" in nombre
        _caja(ax, x, 0.75, 2.0, 0.62, nombre, fondo=AMBAR_CLARO if fuera else HIELO,
              borde=AMBAR if fuera else SUAVE, tam=8.5)

    abajo_i, arriba_1 = yi - h / 2, y1 + h / 2
    usa = [
        ((1.2, abajo_i), (1.2, arriba_1)),                 # barra_lateral -> pedidos_csv
        ((4.0, abajo_i), (3.3, arriba_1)),                 # datos -> planes
        ((4.7, abajo_i), (5.4, arriba_1)),                 # datos -> optimizador
        ((5.0, abajo_i), (7.3, arriba_1)),                 # datos -> combustible
        ((9.6, abajo_i), (9.6, arriba_1)),                 # mapa -> trazados
        ((11.7, abajo_i - 0.1), (11.7, arriba_1 + 0.1)),   # pestanas -> analisis
        ((5.4, y1 - h / 2), (5.4, y2 + h / 2)),            # optimizador -> viajes
        ((13.8, y1 - h / 2), (13.8, y2 + h / 2)),          # comparativa -> generador
        ((2.0, y2 - h / 2), (1.3, 1.07)),                  # gold -> script SQL
        ((2.5, y2 - h / 2), (3.2, 1.07)),                  # gold -> capa Gold
        ((7.5, y1 - h / 2), (7.5, 1.07)),                  # combustible -> Ministerio
        ((9.6, y1 - h / 2), (9.6, 1.07)),                  # trazados -> OSRM
    ]
    for a, b in usa:
        _flecha(ax, a, b)
    return _guardar(fig, "componentes.png")


def secuencia() -> Path:
    """Diagrama de secuencia de «Calcular rutas»: del clic del usuario al mapa dibujado."""
    actores = ["Usuario", "Barra lateral", "datos.py", "Plan guardado\n(capa Gold)", "Optimizador\n(OR-Tools + CP-SAT)",
               "mapa.py", "Tramos\n(capa Gold / OSRM)"]
    xs = [1.2 + i * 2.35 for i in range(len(actores))]
    fig, ax = _lienzo(16.4, 10.6)
    _titulo(ax, 0.2, 10.45, "Secuencia: «Calcular rutas»",
            "Qué pasa desde que el usuario pulsa el botón hasta que ve las rutas en el mapa.")
    arriba, abajo = 9.0, 0.5
    for x, nombre in zip(xs, actores, strict=True):
        oscuro = nombre == "Usuario"
        _caja(ax, x, arriba, 2.0, 0.85, nombre, fondo=PETROLEO if oscuro else CLARO, borde=PETROLEO if oscuro else RUTA,
              color_titulo="white" if oscuro else PETROLEO, tam=9)
        ax.plot([x, x], [arriba - 0.45, abajo], color=LINEA, linewidth=1.2, linestyle=(0, (4, 3)), zorder=0)

    pasos = [
        (0, 1, "pulsa «Calcular rutas»", False),
        (1, 2, "planificar(capacidad, velocidad, coste, espera)", False),
        (2, 3, "¿valores por defecto y pedidos reales?", False),
        (3, 2, "sí: plan ya calculado (44 camiones)", True),
        (2, 4, "si no: resolver(pedidos, …)", False),
        (4, 4, "rutas (GLS) y CP-SAT\n    quita camiones", False),
        (4, 2, "PlanRutas: camiones, viajes, km", True),
        (2, 1, "coste = km × €/km (fijo o gasóleo de hoy)", True),
        (1, 0, "resumen: camiones, viajes, km, coste", True),
        (1, 5, "dibujar las rutas del plan", False),
        (5, 6, "tramos de cada viaje", False),
        (6, 5, "geometría por carretera", True),
        (5, 0, "mapa con las rutas", True),
    ]
    y = arriba - 0.95
    paso_y = (arriba - 1.2 - abajo) / len(pasos)
    for i, (a, b, texto, vuelta) in enumerate(pasos, 1):
        color = SUAVE if vuelta else RUTA
        if a == b:  # mensaje a sí mismo
            x = xs[a]
            ax.add_patch(FancyArrowPatch((x, y + 0.08), (x, y - 0.32), connectionstyle="arc3,rad=-1.6",
                                         arrowstyle="-|>", mutation_scale=12, color=color, linewidth=1.4))
            ax.text(x + 0.42, y - 0.12, f"{i}. {texto}", fontsize=8.3, color=PETROLEO, va="center")
        else:
            _flecha(ax, (xs[a], y), (xs[b], y), "", color=color, discontinua=vuelta)
            ax.text((xs[a] + xs[b]) / 2, y + 0.07, f"{i}. {texto}", fontsize=8.3, color=PETROLEO, ha="center",
                    va="bottom", bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.8})
        y -= paso_y
    ax.text(0.2, 0.05, "— llamada      - - - respuesta", fontsize=8.5, color=SUAVE)
    return _guardar(fig, "secuencia.png")


def main() -> None:
    """Dibuja los tres diagramas."""
    for ruta in (flujo_datos(), componentes(), secuencia()):
        print(f"Escrito {ruta}")


if __name__ == "__main__":
    main()
