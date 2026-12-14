"""Casos de uso da carteira, a partir do snapshot.

Só importa domain (project.md §3): também vai rodar no servidor, que não importa data nem study.

    load_snapshot     lê o snapshot.json (a origem volta como dicionário)
    expected_returns  Π (equilíbrio) e μ (posterior) dos ativos escolhidos, acima do CDI
    build_portfolio   recorta Σ para os ativos escolhidos e roda prior -> posterior -> optimize
    market_portfolio  carteira de mercado dos mesmos ativos, para comparar
    save_portfolio    grava a carteira (Portfolio) em dados/carteiras/<id>.json
    load_portfolio    lê uma carteira gravada
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pandas as pd

from bl.domain.model import optimize, posterior, prior
from bl.domain.parameters import ModelParameters
from bl.domain.portfolio import Portfolio, Strategy
from bl.domain.views import View

DATA_DIR = Path(__file__).resolve().parents[2] / "dados"
SNAPSHOT_PATH = DATA_DIR / "snapshot.json"
PORTFOLIO_DIR = DATA_DIR / "carteiras"


def load_snapshot(path: Path = SNAPSHOT_PATH) -> dict:
    """Lê o snapshot: sigma como DataFrame, market_caps como Series, datas como date.

    provenance volta como dicionário (fonte -> campos). Levanta FileNotFoundError se não houver snapshot.
    """
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    tickers = raw["tickers"]
    return {
        "generated_at": raw["generated_at"],
        "data_as_of": date.fromisoformat(raw["data_as_of"]),
        "tickers": tickers,
        "sigma": pd.DataFrame(raw["sigma"], index=tickers, columns=tickers),
        "market_caps": pd.Series(raw["market_caps"], dtype=float).loc[tickers],
        "delta": float(raw["delta"]),
        "provenance": raw["provenance"],
    }


def _check_tickers(snapshot: dict, tickers: list[str]) -> None:
    """Levanta ValueError se houver ticker repetido ou fora do snapshot."""
    if len(set(tickers)) != len(tickers):
        raise ValueError(f"tickers repetidos: {tickers}")
    missing = [t for t in tickers if t not in snapshot["tickers"]]
    if missing:
        raise ValueError(f"ativos fora do snapshot: {missing}; disponíveis: {snapshot['tickers']}")


def expected_returns(
    snapshot: dict,
    tickers: list[str],
    views: list[View],
    params: ModelParameters,
) -> pd.DataFrame:
    """Retornos esperados dos ativos escolhidos, em excesso ao CDI, ao ano.

    Colunas: "equilíbrio" (Π, do prior) e "posterior" (μ, Π combinado com as views).
    """
    _check_tickers(snapshot, tickers)
    sigma = snapshot["sigma"].loc[tickers, tickers]
    pi = prior(snapshot["market_caps"], sigma, params)
    mu = posterior(pi, views, sigma, params)
    return pd.DataFrame({"equilíbrio": pi, "posterior": mu})


def build_portfolio(
    snapshot: dict,
    tickers: list[str],
    views: list[View],
    params: ModelParameters,
    name: str,
) -> Portfolio:
    """Carteira Black-Litterman dos ativos escolhidos, na data dos dados do snapshot; guarda as views."""
    mu = expected_returns(snapshot, tickers, views, params)["posterior"]
    sigma = snapshot["sigma"].loc[tickers, tickers]
    return optimize(mu, sigma, params, snapshot["data_as_of"], name, views)


def market_portfolio(snapshot: dict, tickers: list[str]) -> Portfolio:
    """Carteira de mercado dos ativos escolhidos: market caps renormalizados."""
    _check_tickers(snapshot, tickers)
    caps = snapshot["market_caps"].loc[tickers]
    return Portfolio(
        weights=caps / caps.sum(),
        reference_date=snapshot["data_as_of"],
        name=f"Mercado - {snapshot['data_as_of']:%m/%Y}",
        strategy=Strategy.MARKET,
    )


def save_portfolio(portfolio: Portfolio, directory: Path = PORTFOLIO_DIR) -> Path:
    """Grava a carteira em directory/<id>.json e devolve o caminho."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{portfolio.id}.json"
    path.write_text(json.dumps(portfolio.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_portfolio(path: Path) -> Portfolio:
    """Lê uma carteira gravada por save_portfolio."""
    return Portfolio.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
