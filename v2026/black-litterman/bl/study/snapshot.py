"""Snapshot: o único insumo de mercado do servidor (A-14).

A rotina local (make_snapshot) coleta pelo pipeline, calcula Σ e grava um snapshot.json
com os campos do project.md (§5.3). A leitura é bl.services.portfolio_builder.load_snapshot,
porque o servidor não importa study.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from bl.core import covariance, excess_returns, simple_returns
from bl.data.pipeline import run_dataset
from bl.data.provenance import Provenance
from bl.data.storage import DATA_DIR

SNAPSHOT_PATH = DATA_DIR / "snapshot.json"


def build_snapshot(
    sigma: pd.DataFrame,
    market_caps: pd.Series,
    delta: float,
    data_as_of: date,
    provenance: dict[str, Provenance],
    generated_at: datetime | None = None,
) -> dict:
    """Snapshot no formato do project.md (§5.3), pronto para virar JSON.

    tickers segue a ordem de sigma.index; sigma e market_caps são gravados nessa ordem.
    Levanta ValueError se Σ não for quadrada com os mesmos tickers, se tiver valores não finitos,
    se faltar market cap de algum ativo, se algum market cap não for > 0, ou se delta não for > 0.
    """
    tickers = list(sigma.index)
    if list(sigma.columns) != tickers:
        raise ValueError("sigma deve ter os mesmos tickers no índice e nas colunas, na mesma ordem")
    if not np.isfinite(sigma.to_numpy()).all():
        raise ValueError("sigma com valores vazios ou infinitos")
    missing = [t for t in tickers if t not in market_caps.index]
    if missing:
        raise ValueError(f"sem market cap para {missing}")
    caps = market_caps.loc[tickers]
    if not (caps > 0).all():
        raise ValueError(f"market cap não positivo: {caps[~(caps > 0)].to_dict()}")
    if not delta > 0:
        raise ValueError(f"delta deve ser > 0; veio {delta}")

    return {
        "generated_at": (generated_at or datetime.now(timezone.utc)).isoformat(),
        "data_as_of": data_as_of.isoformat(),
        "tickers": tickers,
        "sigma": sigma.to_numpy(dtype=float).tolist(),
        "market_caps": {t: float(caps[t]) for t in tickers},
        "delta": float(delta),
        "provenance": {name: p.to_dict() for name, p in provenance.items()},
    }


def save_snapshot(snapshot: dict, path: Path = SNAPSHOT_PATH) -> None:
    """Grava o snapshot em JSON.

    Escreve primeiro em <nome>.tmp e só depois troca pelo arquivo definitivo:
    se a gravação falhar no meio, o snapshot anterior continua valendo (FR-COL-08).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def make_snapshot(
    tickers: list[str],
    start: date,
    end: date,
    delta: float = 2.5,
    directory: Path = DATA_DIR,
) -> dict:
    """Rotina local: coleta pelo pipeline, calcula Σ dos excessos de retorno e monta o snapshot.

    start, end: janela de estimação de Σ; os dados vão até o último mês completo antes de end.
    data_as_of é esse mês, e o market cap é o do último dia dele.
    Levanta ValueError se o market cap não for do mesmo fim de mês dos retornos.
    Os dados coletados ficam gravados em directory, como em qualquer run_dataset.
    """
    prices, p_prices = run_dataset("prices", directory, tickers=tickers, start=start, end=end)
    cdi, p_cdi = run_dataset("cdi", directory, start=start, end=end)
    caps, p_caps = run_dataset("market_caps", directory, tickers=tickers, as_of=end)

    excess = excess_returns(simple_returns(prices), cdi)
    data_as_of = excess.index[-1].date()
    if p_caps.period_end != data_as_of:
        raise ValueError(f"market cap de {p_caps.period_end}, mas os retornos vão até {data_as_of}")

    sigma = covariance(excess)
    return build_snapshot(
        sigma=sigma,
        market_caps=caps,
        delta=delta,
        data_as_of=data_as_of,
        provenance={"prices": p_prices, "cdi": p_cdi, "market_caps": p_caps},
    )
