import sys
from pathlib import Path

import folium

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from trazados_browser import añadir_trazados_osrm


def test_inserta_el_trazado_osrm_despues_de_inicializar_el_mapa():
    mapa = folium.Map(location=[41.5, 2.4])
    añadir_trazados_osrm(mapa, [{
        "paradas": [[41.5381, 2.4445], [41.6176, 0.62]],
        "color": "#123456",
        "tooltip": "Camión 1",
    }])

    html = mapa.get_root().render()
    inicializacion = html.index(f"var {mapa.get_name()}")
    trazado = html.index("fetch(url)")

    assert inicializacion < trazado
    assert "https://router.project-osrm.org/route/v1/driving/" in html
    assert "[[41.5381,2.4445],[41.6176,0.62]]" in html
