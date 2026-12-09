"""La tabla de requisitos (docs/requisitos.md) solo nombra tests y archivos que existen."""
import ast
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
TABLA = (RAIZ / "docs" / "requisitos.md").read_text(encoding="utf-8")


def _funciones_test(archivo: Path) -> set[str]:
    """Nombres de las funciones test_ de un archivo."""
    arbol = ast.parse(archivo.read_text(encoding="utf-8"))
    return {n.name for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")}


def test_cada_test_de_la_tabla_existe():
    """Si se renombra o borra un test, la tabla de trazabilidad tiene que cambiar también."""
    citados = re.findall(r"`(tests/[\w/]+\.py)::(\w+)`", TABLA)
    assert len(citados) > 20
    faltan = [f"{a}::{f}" for a, f in citados if f not in _funciones_test(RAIZ / a)]
    assert not faltan, f"Tests citados en docs/requisitos.md que no existen: {faltan}"


def test_cada_archivo_de_la_tabla_existe():
    """Los archivos que se citan (resultados, CI, diagramas) están en el repositorio."""
    rutas = re.findall(r"`((?:docs|\.github)/[\w./-]+\.\w+|pyproject\.toml)`", TABLA)
    faltan = [r for r in rutas if not (RAIZ / r).exists()]
    assert not faltan, f"Archivos citados que no existen: {faltan}"


def test_todos_los_requisitos_tienen_quien_los_cubra():
    """Ninguna fila de la tabla se queda sin test ni archivo en la última columna."""
    filas = [f for f in TABLA.splitlines() if re.match(r"\| RN?F-", f)]
    assert len(filas) >= 15
    for fila in filas:
        assert "`" in fila.split("|")[-2], fila
