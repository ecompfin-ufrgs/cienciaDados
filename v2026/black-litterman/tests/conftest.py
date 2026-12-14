"""Configuração comum dos testes (pytest).

Roda da pasta black-litterman:  python -m pytest tests
Os testes não acessam a rede (tests.md): as fontes externas são trocadas por funções falsas.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]  # pasta black-litterman
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bl.data.provenance import Provenance  # noqa: E402
from bl.study.snapshot import build_snapshot, save_snapshot  # noqa: E402

TICKERS = ["AAAA3", "BBBB4", "CCCC3", "DDDD3", "EEEE3"]
DATA_AS_OF = date(2026, 11, 30)


@pytest.fixture
def sigma() -> pd.DataFrame:
    """Σ anual fictícia de 5 ativos, com correlação constante de 0,4."""
    vol = np.array([0.30, 0.25, 0.20, 0.35, 0.22])
    corr = np.full((5, 5), 0.4) + 0.6 * np.eye(5)
    return pd.DataFrame(np.outer(vol, vol) * corr, index=TICKERS, columns=TICKERS)


@pytest.fixture
def caps() -> pd.Series:
    """Market caps fictícios dos 5 ativos."""
    return pd.Series([400e9, 200e9, 120e9, 90e9, 70e9], index=TICKERS)


@pytest.fixture
def snapshot_path(tmp_path: Path, sigma: pd.DataFrame, caps: pd.Series) -> Path:
    """snapshot.json fictício, gravado pelo study numa pasta temporária."""
    path = tmp_path / "snapshot.json"
    save_snapshot(build_snapshot(sigma, caps, 2.5, DATA_AS_OF, {"prices": Provenance.snapshot("teste")}), path)
    return path
