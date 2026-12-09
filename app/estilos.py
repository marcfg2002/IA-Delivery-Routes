"""Estilos CSS del simulador (colores de paleta.py, fuentes y componentes)."""
from __future__ import annotations

from paleta import CADUCIDAD, HIELO, LINEA, PETROLEO, RUTA

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Archivo:wght@500;700;800&family=Public+Sans:wght@400;500;600&display=swap');

html, body, [class*="css"], .stMarkdown, .stText, p, label, input, button {{
    font-family: 'Public Sans', sans-serif;
}}
h1, h2, h3, h4, .titular {{ font-family: 'Archivo', sans-serif; letter-spacing: -0.01em; }}
.block-container {{ padding-top: 2.2rem; max-width: 1280px; }}

/* Cabecera */
.cabecera {{ display: flex; align-items: flex-end; justify-content: space-between; gap: 1rem; flex-wrap: wrap; }}
.cabecera h1 {{ font-size: 2.6rem; font-weight: 800; color: {PETROLEO}; margin: 0; padding: 0; line-height: 1.05; }}
.cabecera p {{ color: #4E6A70; margin: .35rem 0 0; font-size: 1rem; }}
.sello {{ border: 1.5px solid {PETROLEO}; border-radius: 999px; padding: .3rem .8rem;
          font-size: .85rem; color: {PETROLEO}; white-space: nowrap; }}

/* Tira de expedición: las cifras como paradas de una ruta */
.tira {{ position: relative; display: grid; grid-template-columns: repeat(5, 1fr);
         margin: 2rem 0 1.6rem; }}
.tira::before {{ content: ""; position: absolute; left: 10%; right: 10%; top: 13px;
                 border-top: 3px dashed {RUTA}; }}
.parada {{ position: relative; text-align: center; padding: 0 .5rem; }}
.parada .punto {{ width: 22px; height: 22px; border-radius: 50%; margin: 3px auto .7rem;
                  background: {HIELO}; border: 4px solid {RUTA}; position: relative; z-index: 1;
                  box-sizing: border-box; }}
.parada.origen .punto {{ background: {PETROLEO}; border-color: {PETROLEO}; width: 28px; height: 28px; margin-top: 0;
                         border-radius: 4px; transform: rotate(45deg) scale(.8); }}
.parada .valor {{ font-family: 'Archivo', sans-serif; font-weight: 800; font-size: 2rem;
                  color: {PETROLEO}; line-height: 1; }}
.parada .que {{ color: #4E6A70; font-size: .9rem; margin-top: .3rem; }}
.parada.final .valor {{ color: {RUTA}; }}
.parada.final .punto {{ background: {RUTA}; }}
.parada .nota {{ color: #7A9196; font-size: .78rem; margin-top: .15rem; }}
@media (max-width: 760px) {{
  .tira {{ grid-template-columns: repeat(2, 1fr); row-gap: 1.4rem; }}
  .tira::before {{ display: none; }}
}}

/* Barra lateral */
section[data-testid="stSidebar"] {{ background: {PETROLEO}; }}
section[data-testid="stSidebar"] p, section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] .lateral-titulo, section[data-testid="stSidebar"] .lateral-texto {{ color: #E8F1F2; }}
section[data-testid="stSidebar"] .stButton button,
section[data-testid="stSidebar"] [data-testid="stDownloadButton"] button {{
    background: {RUTA}; border: none; color: white; font-weight: 600; padding: .65rem 1rem; }}
section[data-testid="stSidebar"] .stButton button:hover,
section[data-testid="stSidebar"] [data-testid="stDownloadButton"] button:hover {{
    background: #0B6870; color: white; }}
section[data-testid="stSidebar"] .stButton button p,
section[data-testid="stSidebar"] [data-testid="stDownloadButton"] button p {{ color: white; }}
/* Bloque del CSV en la barra lateral: fondo oscuro y textos legibles */
section[data-testid="stSidebar"] [data-testid="stExpander"] details {{
    background: transparent; border: 1px solid rgba(232, 241, 242, .35); border-radius: .6rem; }}
section[data-testid="stSidebar"] [data-testid="stExpander"] summary,
section[data-testid="stSidebar"] [data-testid="stExpander"] summary * {{
    background: transparent; color: #E8F1F2; fill: #E8F1F2; }}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {{ background: rgba(232, 241, 242, .08);
    border: 1px dashed rgba(232, 241, 242, .45); }}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] * {{ color: #E8F1F2; }}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button {{ background: #E8F1F2; border: none; }}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button,
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button * {{ color: {PETROLEO}; }}
section[data-testid="stSidebar"] [data-testid="stFileChipName"],
section[data-testid="stSidebar"] [data-testid="stFileChipName"] ~ * {{ color: {PETROLEO}; }}
section[data-testid="stSidebar"] [data-testid="stDownloadButton"] button * {{ color: white; }}
.lateral-titulo {{ font-family: 'Archivo', sans-serif; font-weight: 700; font-size: 1.3rem; margin-bottom: .2rem; }}
.lateral-texto {{ font-size: .88rem; opacity: .8; margin-bottom: 1.2rem; }}

/* Pestañas */
.stTabs [data-baseweb="tab-list"] {{ gap: 1.6rem; border-bottom: 1px solid {LINEA}; }}
.stTabs [data-baseweb="tab"] p {{ font-family: 'Archivo', sans-serif; font-weight: 700; font-size: 1rem; }}

/* Selector del coeficiente de correlación en píldoras */
.st-key-metodo_correlacion [role="radiogroup"] {{ gap: .45rem; }}
.st-key-metodo_correlacion [data-testid="stRadioOption"] {{
    border: 1.5px solid {LINEA}; border-radius: 999px; padding: .3rem .9rem; margin: 0; background: white;
    cursor: pointer; transition: transform .15s ease; }}
.st-key-metodo_correlacion [data-testid="stRadioOption"] > div > div:first-child {{ display: none; }}
.st-key-metodo_correlacion [data-testid="stRadioOption"]:hover {{ transform: translateY(-1px); }}
.st-key-metodo_correlacion [data-testid="stRadioOption"]:has(input:checked) {{
    background: {RUTA}; border-color: {RUTA}; }}
.st-key-metodo_correlacion [data-testid="stRadioOption"]:has(input:checked) p {{ color: white; font-weight: 600; }}

/* Leyenda del mapa */
.leyenda {{ display: flex; gap: 1.2rem; flex-wrap: wrap; font-size: .85rem; color: #4E6A70; margin: .2rem 0 .8rem; }}
.leyenda span {{ display: inline-flex; align-items: center; gap: .4rem; }}
.leyenda i {{ width: 12px; height: 12px; border-radius: 50%; display: inline-block; }}

/* Resultado del plan */
.plan {{ display: flex; flex-wrap: wrap; gap: 2.4rem; align-items: baseline; border: 1.5px solid {RUTA};
         border-radius: 8px; padding: 1rem 1.4rem; margin: 0 0 1.4rem; background: white; }}
.plan .cifra {{ font-family: 'Archivo', sans-serif; font-weight: 800; font-size: 1.7rem; color: {PETROLEO};
                line-height: 1; }}
.plan .cifra.ruta {{ color: {RUTA}; }}
.plan .que {{ color: #4E6A70; font-size: .85rem; margin-top: .25rem; }}
.plan .estado {{ flex-basis: 100%; font-size: .9rem; color: {PETROLEO}; margin-top: -.6rem; }}
.plan.viejo {{ border-style: dashed; opacity: .6; }}

/* Aviso de caducidad */
.caducidad {{ border-left: 4px solid {CADUCIDAD}; background: #FFF8E6; padding: .8rem 1rem;
              border-radius: 0 6px 6px 0; font-size: .92rem; color: #5A4300; margin-top: 1rem; max-width: 70ch; }}
.como {{ max-width: 70ch; }}

/* Recuadro de conclusión (análisis y calidad de datos) */
.recuadro {{ border-left: 4px solid {RUTA}; background: #E6F2F3; padding: .8rem 1rem; border-radius: 0 6px 6px 0;
             font-size: .92rem; color: {PETROLEO}; margin-top: 1rem; max-width: 85ch; }}

:focus-visible {{ outline: 2px solid {CADUCIDAD} !important; outline-offset: 2px; }}
</style>
"""
