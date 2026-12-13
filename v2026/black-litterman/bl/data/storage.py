"""Gravação e leitura local dos dados coletados, para não baixar de novo.

Cada conjunto vira dados/<name>.parquet, com a origem ao lado em dados/<name>.json.
A pasta dados/ fica fora do git (.gitignore).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

from bl.data.provenance import Provenance

DATA_DIR = Path(__file__).resolve().parents[2] / "dados"  # pasta black-litterman/dados
_NAME = re.compile(r"[a-z0-9_]+")  # só minúsculas, dígitos e _, para o nome virar arquivo sem surpresa


def _paths(name: str, directory: Path) -> tuple[Path, Path]:
    """Caminhos do parquet e do json de um conjunto."""
    if not _NAME.fullmatch(name):
        raise ValueError(f"nome inválido: {name!r} (use minúsculas, dígitos e _)")
    return directory / f"{name}.parquet", directory / f"{name}.json"


def save(
    data: pd.DataFrame | pd.Series,
    name: str,
    provenance: Provenance,
    directory: Path = DATA_DIR,
) -> Path:
    """Grava em dados/<name>.parquet, com a origem ao lado em <name>.json.

    O parquet só guarda tabelas; uma Series vira tabela de uma coluna,
    e o json registra que era Series para o load devolver o mesmo tipo.
    Devolve o caminho do parquet.
    """
    parquet, meta = _paths(name, directory)
    directory.mkdir(parents=True, exist_ok=True)

    is_series = isinstance(data, pd.Series)
    frame = data.to_frame(name=data.name if data.name is not None else name) if is_series else data
    frame.to_parquet(parquet)

    meta.write_text(
        json.dumps(
            {"kind": "series" if is_series else "frame", "provenance": provenance.to_dict()},
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return parquet


def load(name: str, directory: Path = DATA_DIR) -> tuple[pd.DataFrame | pd.Series, Provenance]:
    """Lê o dado e a origem gravados; levanta FileNotFoundError se não existirem."""
    parquet, meta = _paths(name, directory)
    if not exists(name, directory):
        raise FileNotFoundError(f"conjunto {name!r} não gravado em {directory}")

    info = json.loads(meta.read_text(encoding="utf-8"))
    data = pd.read_parquet(parquet)
    if info["kind"] == "series":
        data = data.iloc[:, 0]
    return data, Provenance.from_dict(info["provenance"])


def exists(name: str, directory: Path = DATA_DIR) -> bool:
    """Se o dado já foi gravado (parquet e json, os dois)."""
    parquet, meta = _paths(name, directory)
    return parquet.exists() and meta.exists()
