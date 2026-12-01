"""Pruebas de la configuración de Render (despliegue del simulador)."""
from pathlib import Path

RENDER_YAML = Path(__file__).resolve().parents[1] / "render.yaml"


def test_arranca_el_simulador_en_el_puerto_de_render():
    texto = RENDER_YAML.read_text(encoding="utf-8")

    assert "streamlit run app/app.py" in texto
    assert "--server.port $PORT" in texto
    assert "--server.address 0.0.0.0" in texto


def test_instala_las_dependencias_con_python_3_12():
    texto = RENDER_YAML.read_text(encoding="utf-8")

    assert "pip install -r requirements.txt" in texto
    assert "PYTHON_VERSION" in texto and "3.12" in texto
