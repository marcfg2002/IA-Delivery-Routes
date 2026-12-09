"""
Animaciones del simulador (issue #10).

- Solo se animan `transform` y `opacity` (más los contadores de las cifras), para que vaya fluido.
- Todo se desactiva si el sistema pide reducir el movimiento (`prefers-reduced-motion`).
- La entrada de la tira (ruta, camión y cifras) dura menos de 2 s y solo se ve la primera vez
  que se abre la página; después solo se vuelve a animar el mínimo de camiones cuando cambia.
"""
from __future__ import annotations

from collections.abc import MutableMapping
from functools import cache
from string import Template

from formato import separador_miles
from paleta import HIELO, PETROLEO, RUTA, FranjaDistancia

INICIO_RUTA_S = 0.15     # el camión sale de Mataró
DURACION_RUTA_S = 1.0    # de Mataró a la última parada
DURACION_CIFRA_S = 0.65  # cada cifra cuenta desde 0 al llegar el camión
# Entrada en 3D: la tira empieza girada como una carretera que se aleja desde Mataró, cada
# parada se levanta de cara al usuario al llegar el camión y al final la carretera gira de frente
DURACION_APARECER_S = 0.2
INICIO_GIRO_S = 1.4
DURACION_GIRO_S = 0.5
FIN_ENTRADA_S = INICIO_GIRO_S + DURACION_GIRO_S
GIRO_Y_GRADOS = 52       # la carretera se aleja hacia la derecha
GIRO_X_GRADOS = -7       # y sube un poco hacia el horizonte (más, y taparía la cabecera)
PERSPECTIVA_PX = 850
NUM_PARADAS = 5
MAX_GRUPOS = 3           # cifras de hasta 999.999.999
INICIO_MAPA_S = 0.2      # primera oleada de pedidos en el mapa
PASO_ONDA_S = 0.25       # retraso entre una franja de distancia y la siguiente

CLAVE_ENTRADA = "animacion_entrada_vista"
CLAVE_MINIMO = "animacion_minimo_anterior"
CLAVE_CAMBIOS = "animacion_cambios"
# Una animación CSS solo vuelve a empezar si cambia su nombre: con dos cambios seguidos del
# mínimo, la parada final alterna entre estas dos clases (cada una con su animación gemela)
CLASES_CAMBIO = ("cambio-par", "cambio-impar")

CAMION_SVG = (
    '<svg viewBox="0 0 34 24" width="34" height="24" aria-hidden="true">'
    f'<rect x="1" y="3" width="20" height="13" rx="2" fill="{RUTA}"/>'
    '<rect x="4" y="8.6" width="14" height="1.6" rx=".8" fill="white" opacity=".55"/>'
    f'<path d="M21 7h6.5l4.5 5v4H21z" fill="{PETROLEO}"/>'
    '<path d="M23 8.6h3.7l2.7 3.1H23z" fill="white" opacity=".85"/>'
    f'<circle cx="7" cy="18" r="3.2" fill="{PETROLEO}" stroke="white" stroke-width="1.5"/>'
    f'<circle cx="26.5" cy="18" r="3.2" fill="{PETROLEO}" stroke="white" stroke-width="1.5"/>'
    "</svg>"
)
# Cortina que destapa la ruta y camión que la recorre (solo en la entrada)
RECORRIDO_HTML = (
    '<div class="calzada"></div><div class="cortina"></div>'
    f'<div class="camino"><div class="recorrido"><span class="camion">{CAMION_SVG}</span></div></div>'
)


def llegada_s(indice: int) -> float:
    """Segundo en el que el camión llega a la parada `indice` (0 = Mataró)."""
    return INICIO_RUTA_S + DURACION_RUTA_S * indice / (NUM_PARADAS - 1)


def grupos_de_miles(valor: int) -> list[int]:
    """Parte un número en grupos de tres cifras: 819617 -> [819, 617]."""
    return [int(grupo) for grupo in f"{valor:,}".split(",")]


def cifra_animada(valor: int, separador: str | None = None) -> str:
    """Número que cuenta desde 0. El texto real queda oculto para lectores de pantalla y tests.
    `separador` es el de los miles (por defecto, el del idioma activo)."""
    separador = separador_miles() if separador is None else separador
    if valor < 0:
        raise ValueError(f"Solo se animan cifras positivas: {valor}")
    grupos = grupos_de_miles(valor)
    if len(grupos) > MAX_GRUPOS:
        raise ValueError(f"Cifra demasiado grande para animar: {valor}")
    texto = f"{valor:,}".replace(",", separador)
    variables = ";".join(f"--g{i}:{grupo}" for i, grupo in enumerate(grupos))
    return (f'<span class="sr">{texto}</span>'
            f'<span class="cifra g{len(grupos)}" aria-hidden="true" '
            f'style="{variables};min-width:{len(texto)}ch"></span>')


def estado_animacion(estado: MutableMapping, minimo: int) -> tuple[bool, str]:
    """
    (entrada, clase_cambio) para la tira de cifras:
    - entrada: True solo la primera vez que se abre la página.
    - clase_cambio: "" si el mínimo de camiones no ha cambiado; si ha cambiado, una de
      CLASES_CAMBIO, alternando en cada cambio para que la animación vuelva a empezar.
    """
    entrada = CLAVE_ENTRADA not in estado
    anterior = estado.get(CLAVE_MINIMO, minimo)
    estado[CLAVE_ENTRADA] = True
    estado[CLAVE_MINIMO] = minimo
    if entrada or anterior == minimo:
        return entrada, ""
    cambios = estado.get(CLAVE_CAMBIOS, 0) + 1
    estado[CLAVE_CAMBIOS] = cambios
    return False, CLASES_CAMBIO[cambios % len(CLASES_CAMBIO)]


def clase_franja(franja: FranjaDistancia) -> str:
    """Clase CSS de un pedido del mapa según su franja de distancia (para las oleadas)."""
    return f"pedido franja-{list(FranjaDistancia).index(franja)}"


def _retrasos_paradas() -> str:
    """Reglas CSS para que cada parada de la tira aparezca cuando el camión llega a ella."""
    reglas = []
    for k in range(1, NUM_PARADAS + 1):
        llega, texto = llegada_s(k - 1), llegada_s(k - 1) + 0.05
        p = f".tira.intro .parada:nth-child({k})"
        reglas.append(f"{p} .punto {{ animation-delay: {llega:.2f}s; }}")
        reglas.append(f"{p} .valor, {p} .que, {p} .nota, {p} .cifra {{ animation-delay: {texto:.2f}s; }}")
    return "\n".join(reglas)


def _escena_3d() -> str:
    """Keyframes de la carretera en 3D y de cada parada, que gira al revés para mirar de frente."""
    girada = f"perspective({PERSPECTIVA_PX}px) rotateX({GIRO_X_GRADOS}deg) rotateY({GIRO_Y_GRADOS}deg)"
    de_frente = f"perspective({PERSPECTIVA_PX}px) rotateX(0deg) rotateY(0deg)"
    contra = f"rotateY({-GIRO_Y_GRADOS}deg) rotateX({-GIRO_X_GRADOS}deg)"  # deshace el giro de la tira
    recta = "rotateY(0deg) rotateX(0deg)"
    quieta = 100 * INICIO_GIRO_S / FIN_ENTRADA_S
    reglas = [
        f"@keyframes carretera-3d {{ 0% {{ transform: {girada}; }} {quieta:.1f}% {{ transform: {girada}; }} "
        f"100% {{ transform: {de_frente}; }} }}",
        f".tira.intro {{ animation: carretera-3d {FIN_ENTRADA_S:.2f}s ease-in-out backwards; }}",
    ]
    for k in range(1, NUM_PARADAS + 1):
        llega = llegada_s(k - 1)
        dura = FIN_ENTRADA_S - llega
        aparece, gira = 100 * DURACION_APARECER_S / dura, 100 * (INICIO_GIRO_S - llega) / dura
        reglas.append(
            f"@keyframes de-cara-{k} {{ 0% {{ opacity: 0; transform: {contra}; }} "
            f"{aparece:.1f}% {{ opacity: 1; transform: {contra}; }} {gira:.1f}% {{ opacity: 1; transform: {contra}; }} "
            f"100% {{ opacity: 1; transform: {recta}; }} }}")
        reglas.append(f".tira.intro .parada:nth-child({k}) {{ animation: de-cara-{k} {dura:.2f}s ease-in-out "
                      f"{llega:.2f}s backwards; }}")
    return "\n".join(reglas)


_CSS_PAGINA = Template("""
<style>
/* ===== Animaciones (issue #10): solo transform y opacity ===== */
@property --n0 { syntax: '<integer>'; inherits: false; initial-value: 0; }
@property --n1 { syntax: '<integer>'; inherits: false; initial-value: 0; }
@property --n2 { syntax: '<integer>'; inherits: false; initial-value: 0; }
@counter-style tres-cifras { system: extends decimal; pad: 3 "0"; }

@keyframes subir { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
@keyframes aparecer { from { opacity: 0; } to { opacity: 1; } }
@keyframes entrar-izquierda { from { opacity: 0; transform: translateX(-12px); } to { opacity: 1; transform: none; } }
@keyframes contar { from { --n0: 0; --n1: 0; --n2: 0; } }
@keyframes contar-bis { from { --n0: 0; --n1: 0; --n2: 0; } }
@keyframes brotar { from { opacity: 0; transform: scale(0); } to { opacity: 1; transform: scale(1); } }
@keyframes brotar-rombo { from { opacity: 0; transform: rotate(45deg) scale(0); }
                          to { opacity: 1; transform: rotate(45deg) scale(.8); } }
@keyframes latido { 0% { transform: scale(1); } 40% { transform: scale(1.35); } 100% { transform: scale(1); } }
@keyframes latido-bis { 0% { transform: scale(1); } 40% { transform: scale(1.35); } 100% { transform: scale(1); } }
@keyframes onda { from { opacity: .7; transform: scale(1); } to { opacity: 0; transform: scale(2.6); } }
@keyframes onda-bis { from { opacity: .7; transform: scale(1); } to { opacity: 0; transform: scale(2.6); } }
@keyframes destapar { from { transform: translateX(0); } to { transform: translateX(100%); } }
@keyframes conducir { from { transform: translateX(-100%); } to { transform: translateX(0); } }
@keyframes traqueteo { from { transform: translateY(0); } to { transform: translateY(-1px); } }
@keyframes aparcar { to { opacity: 0; } }

/* Cifras que cuentan desde 0: el valor final está en --g0..--g2 y se anima --n0..--n2 */
.sr { position: absolute; width: 1px; height: 1px; margin: -1px; padding: 0; overflow: hidden;
      clip-path: inset(50%); white-space: nowrap; border: 0; }
.cifra { display: inline-block; font-variant-numeric: tabular-nums;
         --n0: var(--g0, 0); --n1: var(--g1, 0); --n2: var(--g2, 0);
         counter-reset: c0 var(--n0) c1 var(--n1) c2 var(--n2); }
.cifra.g1::after { content: counter(c0); }
.cifra.g2::after { content: counter(c0) "$sep" counter(c1, tres-cifras); }
.cifra.g3::after { content: counter(c0) "$sep" counter(c1, tres-cifras) "$sep" counter(c2, tres-cifras); }

/* Cabecera */
.cabecera > div:first-child { animation: subir .6s ease-out backwards; }
.cabecera .sello { animation: aparecer .6s ease-out .2s backwards; }

/* Tira: una cortina destapa la ruta mientras el camión la recorre; cada parada aparece al llegar */
.tira .cortina, .tira .camino { position: absolute; left: 10%; right: 10%; pointer-events: none; }
.tira .cortina { top: 10px; height: 9px; overflow: hidden; z-index: 0; }
.tira .cortina::after { content: ""; position: absolute; inset: 0; background: $hielo;
                        animation: destapar ${ruta_s}s linear ${inicio_s}s both; }
.tira .camino { top: -8px; height: 24px; z-index: 2; animation: aparcar .3s ease-in ${fin_ruta_s}s both; }
.tira .recorrido { position: absolute; inset: 0; animation: conducir ${ruta_s}s linear ${inicio_s}s both; }
.tira .camion { position: absolute; right: -17px; top: 0; width: 34px; height: 24px; }
.tira .camion svg { display: block; animation: traqueteo .18s ease-in-out infinite alternate; }

/* Escena 3D: la tira gira en perspectiva alrededor de Mataró; las paradas miran siempre de frente */
.tira.intro { transform-style: preserve-3d; transform-origin: 10% 14px; }
.tira.intro .parada { transform-origin: 50% 14px; }
.tira.intro .camino, .tira.intro .recorrido { transform-style: preserve-3d; }
.tira .calzada { position: absolute; left: 7%; right: 7%; top: 0; height: 30px; border-radius: 15px;
                 background: linear-gradient(180deg, #DCE5E7, #C9D6D9); pointer-events: none;
                 transform: translateZ(-20px); animation: aparcar .45s ease-in ${giro_s}s both; }
$escena

.tira.intro .parada .punto { animation: brotar .45s cubic-bezier(.34, 1.56, .64, 1) backwards; }
.tira.intro .parada.origen .punto { animation-name: brotar-rombo; }
.tira.intro .parada .valor, .tira.intro .parada .que,
.tira.intro .parada .nota { animation: subir .45s ease-out backwards; }
.tira.intro .parada .cifra { animation: contar ${cifra_s}s cubic-bezier(.2, .7, .2, 1) backwards; }
$retrasos

/* El mínimo de camiones: onda al llegar y latido + recuento cuando cambia la capacidad */
.tira.intro .parada.final .punto::after, .tira .parada.final.cambio-par .punto::after,
.tira .parada.final.cambio-impar .punto::after {
    content: ""; position: absolute; inset: -4px; border-radius: 50%; border: 2px solid $ruta;
    opacity: 0; animation: onda 1.4s ease-out 2; animation-delay: inherit; }
.tira .parada.final.cambio-impar .punto::after { animation-name: onda-bis; }
.tira .parada.final.cambio-par .punto { animation: latido .6s ease-out; }
.tira .parada.final.cambio-impar .punto { animation: latido-bis .6s ease-out; }
.tira .parada.final.cambio-par .cifra { animation: contar ${cifra_s}s cubic-bezier(.2, .7, .2, 1) backwards; }
.tira .parada.final.cambio-impar .cifra { animation: contar-bis ${cifra_s}s cubic-bezier(.2, .7, .2, 1) backwards; }
.parada .punto { transition: transform .2s ease; }
.parada:not(.origen):hover .punto { transform: scale(1.25); }

/* Pestañas, gráficos, recuadros y avisos entran con suavidad */
.stTabs [role="tabpanel"] { animation: subir .35s ease-out backwards; }
[data-testid="stVegaLiteChart"], [data-testid="stArrowVegaLiteChart"] { animation: subir .5s ease-out .1s backwards; }
[data-testid="stColumn"]:nth-child(2) [data-testid="stVegaLiteChart"],
[data-testid="stColumn"]:nth-child(2) [data-testid="stArrowVegaLiteChart"] { animation-delay: .2s; }
.stTabs [data-testid="stDataFrame"] { animation: aparecer .5s ease-out .1s backwards; }
.recuadro { animation: entrar-izquierda .5s ease-out .3s backwards; }
[data-testid="stAlert"] { animation: subir .35s ease-out backwards; }

/* Botón «Calcular rutas»: se eleva y le cruza un brillo */
section[data-testid="stSidebar"] .stButton button {
    position: relative; overflow: hidden; transition: transform .15s ease; }
section[data-testid="stSidebar"] .stButton button:hover { transform: translateY(-1px); }
section[data-testid="stSidebar"] .stButton button:active { transform: translateY(0) scale(.98); }
section[data-testid="stSidebar"] .stButton button::after {
    content: ""; position: absolute; inset: 0; pointer-events: none;
    background: linear-gradient(110deg, transparent 35%, rgba(255, 255, 255, .3) 50%, transparent 65%);
    transform: translateX(-100%); transition: transform .6s ease; }
section[data-testid="stSidebar"] .stButton button:hover::after { transform: translateX(100%); }

/* Leyenda del mapa */
.leyenda i { transition: transform .2s ease; }
.leyenda span:hover i { transform: scale(1.4); }

@media (max-width: 760px) {
  .tira .cortina, .tira .camino, .tira .calzada { display: none !important; }
  .tira.intro, .tira.intro .parada { animation: none !important; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
  .tira .cortina, .tira .camino, .tira .calzada { display: none !important; }
}
</style>
""")



@cache
def css_animaciones(separador: str = ".") -> str:
    """CSS de la página. `separador` es el de los miles (el del idioma activo)."""
    return _CSS_PAGINA.substitute(
        hielo=HIELO, ruta=RUTA, retrasos=_retrasos_paradas(), escena=_escena_3d(), giro_s=INICIO_GIRO_S,
        inicio_s=INICIO_RUTA_S, ruta_s=DURACION_RUTA_S, cifra_s=DURACION_CIFRA_S,
        fin_ruta_s=round(INICIO_RUTA_S + DURACION_RUTA_S, 2), sep=separador,
    )


CSS_ANIMACIONES = css_animaciones(".")  # versión en español, por compatibilidad

_CSS_MAPA = Template("""<style>
@keyframes brotar { from { opacity: 0; transform: scale(0); } to { opacity: 1; transform: scale(1); } }
@keyframes onda-sede { from { opacity: .7; transform: scale(.6); } to { opacity: 0; transform: scale(2.8); } }
/* Los pedidos brotan en oleadas, de los más cercanos a Mataró a los más lejanos */
.leaflet-overlay-pane path.pedido { transform-box: fill-box; transform-origin: center;
    animation: brotar .55s cubic-bezier(.34, 1.56, .64, 1) backwards; }
$retrasos
.leaflet-overlay-pane path.pedido:hover { stroke: $petroleo; stroke-width: 2.5; }
/* Mataró late */
.sede { position: relative; width: 22px; height: 22px; }
.sede .onda { position: absolute; inset: 0; border-radius: 50%; border: 2px solid $petroleo;
              box-sizing: border-box; animation: onda-sede 2.4s ease-out infinite; }
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
  .sede .onda { display: none; }
}
</style>""")


def css_mapa() -> str:
    """CSS que se inyecta dentro del mapa (Folium va en su propio iframe)."""
    retrasos = "\n".join(
        f".leaflet-overlay-pane path.franja-{i} {{ animation-delay: {INICIO_MAPA_S + i * PASO_ONDA_S:.2f}s; }}"
        for i, _ in enumerate(FranjaDistancia))
    return _CSS_MAPA.substitute(retrasos=retrasos, petroleo=PETROLEO)
