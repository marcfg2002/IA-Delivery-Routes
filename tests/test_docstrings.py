"""Todas las funciones del proyecto llevan un comentario (docstring) que explica qué hacen."""
import ast
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
ARCHIVOS = sorted([*(RAIZ / "src").rglob("*.py"), *(RAIZ / "app").glob("*.py")])


@pytest.mark.parametrize("archivo", ARCHIVOS, ids=lambda p: str(p.relative_to(RAIZ)))
def test_cada_funcion_tiene_docstring(archivo):
    arbol = ast.parse(archivo.read_text(encoding="utf-8"))
    assert ast.get_docstring(arbol), "falta el docstring del módulo"
    sin = [f"{n.name} (línea {n.lineno})" for n in ast.walk(arbol)
           if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) and not ast.get_docstring(n)]
    assert not sin, "sin docstring: " + ", ".join(sin)
