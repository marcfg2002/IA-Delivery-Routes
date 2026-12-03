"""Dibuja las geometrías OSRM desde el navegador, no desde el servidor Streamlit."""
from __future__ import annotations

import json

from branca.element import MacroElement
from jinja2 import Template


class TrazadosOSRM(MacroElement):
    _template = Template("""
    {% macro script(this, kwargs) %}
    (function () {
        const mapa = {{ this._parent.get_name() }};
        const rutas = {{ this.rutas_json }};
        mapa.createPane("rutasOSRM");
        mapa.getPane("rutasOSRM").style.zIndex = 350;

        const capas = rutas.map((ruta) => {
            const linea = L.polyline(ruta.paradas, {
                pane: "rutasOSRM",
                color: ruta.color,
                weight: 2.5,
                opacity: 0.6,
                dashArray: "6 6"
            }).addTo(mapa);
            linea.bindTooltip(ruta.tooltip);
            return { ruta, linea };
        });

        function decodificarPolyline(encoded) {
            const puntos = [];
            let indice = 0;
            let latitud = 0;
            let longitud = 0;
            while (indice < encoded.length) {
                let resultado = 0;
                let desplazamiento = 0;
                let byte;
                do {
                    byte = encoded.charCodeAt(indice++) - 63;
                    resultado |= (byte & 0x1f) << desplazamiento;
                    desplazamiento += 5;
                } while (byte >= 0x20);
                latitud += (resultado & 1) ? ~(resultado >> 1) : (resultado >> 1);

                resultado = 0;
                desplazamiento = 0;
                do {
                    byte = encoded.charCodeAt(indice++) - 63;
                    resultado |= (byte & 0x1f) << desplazamiento;
                    desplazamiento += 5;
                } while (byte >= 0x20);
                longitud += (resultado & 1) ? ~(resultado >> 1) : (resultado >> 1);
                puntos.push([latitud / 1e5, longitud / 1e5]);
            }
            return puntos;
        }

        let siguiente = 0;
        async function trabajador() {
            while (siguiente < capas.length) {
                const capa = capas[siguiente++];
                const coordenadas = capa.ruta.paradas
                    .map(([lat, lon]) => `${lon.toFixed(6)},${lat.toFixed(6)}`)
                    .join(";");
                const url = "https://router.project-osrm.org/route/v1/driving/"
                    + coordenadas + "?overview=simplified&geometries=polyline";
                try {
                    const respuesta = await fetch(url);
                    if (!respuesta.ok) {
                        throw new Error(`HTTP ${respuesta.status}`);
                    }
                    const datos = await respuesta.json();
                    if (datos.code !== "Ok" || !datos.routes || !datos.routes.length) {
                        throw new Error(`OSRM: ${datos.code || "respuesta sin ruta"}`);
                    }
                    const carretera = L.polyline(
                        decodificarPolyline(datos.routes[0].geometry),
                        {
                            pane: "rutasOSRM",
                            color: capa.ruta.color,
                            weight: 2.5,
                            opacity: 0.6
                        }
                    ).addTo(mapa);
                    carretera.bindTooltip(capa.ruta.tooltip);
                    capa.linea.remove();
                } catch (error) {
                    console.warn("No se pudo obtener la geometría de una ruta OSRM:", error);
                }
            }
        }

        Promise.all(Array.from({ length: Math.min(4, capas.length) }, trabajador));
    })();
    {% endmacro %}
    """)

    def __init__(self, rutas: list[dict[str, object]]) -> None:
        super().__init__()
        self._name = "TrazadosOSRM"
        self.rutas_json = json.dumps(rutas, ensure_ascii=True, separators=(",", ":"))


def añadir_trazados_osrm(mapa, rutas: list[dict[str, object]]) -> None:
    TrazadosOSRM(rutas).add_to(mapa)
