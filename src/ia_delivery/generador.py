"""
Generación de escenarios sintéticos a partir de la BBDD real y partición en train / val / test.

El catálogo (Productos, Destinos, Clientes, Provincias) es el real de data/processed.
Lo que se genera son escenarios: lotes de `n_pedidos` pedidos simultáneos cuyos destinos,
clientes, productos y cantidades se muestrean del catálogo y de las distribuciones reales.

Funciones principales:
    perfil_real()          -> distribuciones observadas en la BBDD (líneas/pedido, cantidades)
    generar_escenario()    -> Pedidos + LineasPedido de un escenario
    particionar()          -> reparto de escenarios en train / val / test
    iterar_escenarios()    -> los escenarios de la partición, en orden, sin guardarlos
    generar_dataset()      -> genera todo y lo guarda en data/synthetic
    cargar_escenario()     -> dict de tablas compatible con data.build_orders()
"""
from __future__ import annotations

import argparse
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from ia_delivery.data import PROCESSED_DIR, load_tables

ROOT = Path(__file__).resolve().parents[2]
SYNTHETIC_DIR = ROOT / "data" / "synthetic"
CATALOGO = ["Productos", "Destinos", "Clientes", "Provincias"]


@dataclass(frozen=True)
class GeneradorConfig:
    """Parámetros de los escenarios: pedidos, líneas, número de escenarios, partición y semilla."""
    n_pedidos: int = 500                  # pedidos simultáneos por escenario (enunciado)
    n_escenarios: int = 100
    lineas_por_pedido: int | None = None  # None -> el valor observado en la BBDD real
    frac_train: float = 0.70
    frac_val: float = 0.15                # el resto va a test
    seed: int = 42


CONFIG_POR_DEFECTO = GeneradorConfig()  # la configuración es inmutable: se puede compartir


def perfil_real(tablas: dict[str, pd.DataFrame]) -> dict:
    """Distribuciones observadas en la BBDD real que reutiliza el generador."""
    por_pedido = tablas["LineasPedido"].groupby("IdPedido").size()
    return {
        "lineas_por_pedido": int(round(por_pedido.mean())),
        "cantidades": tablas["LineasPedido"]["Cantidad"].to_numpy(),
        "fecha_pedido": tablas["Pedidos"]["FechaPedido"].min(),
    }


def generar_escenario(
    tablas: dict[str, pd.DataFrame],
    cfg: GeneradorConfig,
    rng: np.random.Generator,
    perfil: dict | None = None,
) -> dict[str, pd.DataFrame]:
    """Un escenario = `n_pedidos` pedidos recibidos a la vez."""
    perfil = perfil or perfil_real(tablas)
    n = cfg.n_pedidos
    n_lineas = cfg.lineas_por_pedido or perfil["lineas_por_pedido"]

    ids_producto = tablas["Productos"]["IdProducto"].to_numpy()
    if n_lineas > len(ids_producto):
        raise ValueError("lineas_por_pedido supera el tamaño del catálogo de productos.")

    ids_pedido = np.arange(1, n + 1)
    pedidos = pd.DataFrame(
        {
            "IdPedido": ids_pedido,
            "FechaPedido": perfil["fecha_pedido"],         # todos simultáneos
            "IdCliente": rng.choice(tablas["Clientes"]["IdCliente"].to_numpy(), n),
            "IdDestino": rng.choice(tablas["Destinos"]["IdDestino"].to_numpy(), n),
        }
    )

    # Productos sin repetir dentro de un pedido: los n_lineas menores de un sorteo aleatorio
    sorteo = rng.random((n, len(ids_producto)))
    elegidos = np.argpartition(sorteo, n_lineas - 1, axis=1)[:, :n_lineas]
    lineas = pd.DataFrame(
        {
            "IdPedido": np.repeat(ids_pedido, n_lineas),
            "NumeroLinea": np.tile(np.arange(1, n_lineas + 1), n),
            "IdProducto": ids_producto[elegidos].ravel(),
            "Cantidad": rng.choice(perfil["cantidades"], n * n_lineas),  # bootstrap de cantidades reales
        }
    )
    return {"Pedidos": pedidos, "LineasPedido": lineas}


def particionar(
    n_escenarios: int, frac_train: float, frac_val: float, rng: np.random.Generator
) -> dict[str, np.ndarray]:
    """Reparte los índices de escenario (1..n) en train / val / test, sin solapes."""
    if frac_train <= 0 or frac_val < 0 or frac_train + frac_val >= 1:
        raise ValueError("Las fracciones deben cumplir frac_train + frac_val < 1.")
    idx = rng.permutation(np.arange(1, n_escenarios + 1))
    n_train = round(n_escenarios * frac_train)
    n_val = round(n_escenarios * frac_val)
    return {
        "train": np.sort(idx[:n_train]),
        "val": np.sort(idx[n_train : n_train + n_val]),
        "test": np.sort(idx[n_train + n_val :]),
    }


def iterar_escenarios(
    tablas: dict[str, pd.DataFrame], cfg: GeneradorConfig = CONFIG_POR_DEFECTO
) -> Iterator[tuple[str, int, dict[str, pd.DataFrame]]]:
    """Genera la partición y sus escenarios en orden: (split, número de escenario, tablas).

    Con la misma configuración y semilla salen los mismos escenarios que guarda generar_dataset.
    """
    perfil = perfil_real(tablas)
    rng = np.random.default_rng(cfg.seed)
    particion = particionar(cfg.n_escenarios, cfg.frac_train, cfg.frac_val, rng)
    for split, indices in particion.items():
        for idx in indices:
            yield split, int(idx), generar_escenario(tablas, cfg, rng, perfil)


def _ruta_escenario(out_dir: Path, split: str, idx: int) -> Path:
    """Carpeta donde se guarda un escenario: <salida>/<split>/escenario_NNNN."""
    return out_dir / split / f"escenario_{idx:04d}"


def generar_dataset(
    out_dir: str | Path = SYNTHETIC_DIR,
    cfg: GeneradorConfig = CONFIG_POR_DEFECTO,
    base_dir: str | Path = PROCESSED_DIR,
) -> pd.DataFrame:
    """Genera todos los escenarios y la partición; devuelve el manifiesto."""
    out_dir = Path(out_dir)
    tablas = load_tables(base_dir)

    catalogo = out_dir / "catalogo"
    catalogo.mkdir(parents=True, exist_ok=True)
    for nombre in CATALOGO:
        tablas[nombre].to_csv(catalogo / f"{nombre}.csv", index=False)

    manifiesto = []
    for split, idx, esc in iterar_escenarios(tablas, cfg):
        carpeta = _ruta_escenario(out_dir, split, idx)
        carpeta.mkdir(parents=True, exist_ok=True)
        esc["Pedidos"].to_csv(carpeta / "Pedidos.csv", index=False)
        esc["LineasPedido"].to_csv(carpeta / "LineasPedido.csv", index=False)
        manifiesto.append({"Escenario": idx, "Split": split})

    manifiesto = pd.DataFrame(manifiesto).sort_values("Escenario").reset_index(drop=True)
    manifiesto.to_csv(out_dir / "particion.csv", index=False)
    return manifiesto


def cargar_escenario(out_dir: str | Path, split: str, idx: int) -> dict[str, pd.DataFrame]:
    """Tablas del escenario con el mismo formato que `load_tables()` (válido para build_orders)."""
    out_dir = Path(out_dir)
    carpeta = _ruta_escenario(out_dir, split, idx)
    tablas = {n: pd.read_csv(out_dir / "catalogo" / f"{n}.csv") for n in CATALOGO}
    tablas["Pedidos"] = pd.read_csv(carpeta / "Pedidos.csv")
    tablas["LineasPedido"] = pd.read_csv(carpeta / "LineasPedido.csv")
    tablas["Pedidos"]["FechaPedido"] = pd.to_datetime(tablas["Pedidos"]["FechaPedido"])
    return tablas


def main() -> None:
    """Lee los argumentos de la línea de comandos y genera los escenarios."""
    p = argparse.ArgumentParser(description="Genera escenarios sintéticos y su partición.")
    p.add_argument("--base", default=str(PROCESSED_DIR), help="carpeta con los CSV reales")
    p.add_argument("--out", default=str(SYNTHETIC_DIR))
    p.add_argument("--escenarios", type=int, default=GeneradorConfig.n_escenarios)
    p.add_argument("--pedidos", type=int, default=GeneradorConfig.n_pedidos)
    p.add_argument("--lineas", type=int, default=None, help="líneas por pedido (por defecto, el real)")
    p.add_argument("--seed", type=int, default=GeneradorConfig.seed)
    a = p.parse_args()

    cfg = GeneradorConfig(
        n_pedidos=a.pedidos, n_escenarios=a.escenarios, lineas_por_pedido=a.lineas, seed=a.seed
    )
    manifiesto = generar_dataset(a.out, cfg, a.base)
    print(manifiesto["Split"].value_counts().to_string())
    print(f"Dataset guardado en {a.out}")


if __name__ == "__main__":
    main()
