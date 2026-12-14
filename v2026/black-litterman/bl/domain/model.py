"""Funções do modelo Black-Litterman.

O modelo não é um objeto: é um processo sem estado que usa os objetos do domínio.
Fluxo: prior -> posterior -> optimize.

Tipos (A-23): entradas e saídas com tickers como rótulos; por dentro, numpy na ordem de sigma.index.
    sigma     pd.DataFrame n x n, índice e colunas = tickers (anualizada)
    pi, mu    pd.Series com n valores, índice = tickers
    P         np.ndarray k x n  (k views, n ativos)
    Q         np.ndarray k
    omega     np.ndarray k x k, diagonal

Π, μ, Σ e as views estão em base anual e em excesso do CDI.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import date

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from bl.domain.errors import InfeasibleOptimizationError, InvalidViewError
from bl.domain.parameters import ModelParameters
from bl.domain.portfolio import Portfolio, Strategy
from bl.domain.views import View


def _check_sigma(sigma: pd.DataFrame) -> None:
    """Σ quadrada, com os mesmos tickers no índice e nas colunas, na mesma ordem."""
    if not sigma.index.equals(sigma.columns):
        raise ValueError("sigma deve ter os mesmos tickers no índice e nas colunas, na mesma ordem")


def _align(series: pd.Series, sigma: pd.DataFrame, what: str) -> np.ndarray:
    """Valores de series na ordem de sigma.index; erro se faltar algum ativo."""
    missing = sigma.index.difference(series.index)
    if len(missing) > 0:
        raise ValueError(f"{what} sem os ativos {sorted(missing)}")
    return series.loc[sigma.index].to_numpy(dtype=float)


def _market_weights(market_caps: pd.Series, sigma: pd.DataFrame) -> np.ndarray:
    """w_mkt na ordem de sigma.index: market caps dos ativos de Σ, renormalizados para somar 1 (A-06)."""
    caps = _align(market_caps, sigma, "market_caps")
    if not (caps > 0).all():
        raise ValueError("market caps devem ser maiores que zero")
    return caps / caps.sum()


def prior(market_caps: pd.Series, sigma: pd.DataFrame, params: ModelParameters) -> pd.Series:
    """Retornos de equilíbrio Π = δ Σ w_mkt, com w_mkt dos market caps.

    market_caps: índice = tickers; pode ter ativos a mais. Só a proporção importa,
    então também servem os pesos da carteira de mercado (Market.market_portfolio).
    Local: prior(market.market_portfolio(data).weights, ...); servidor: prior(snapshot["market_caps"], ...).
    """
    _check_sigma(sigma)
    w = _market_weights(market_caps, sigma)
    pi = params.delta * sigma.to_numpy() @ w
    return pd.Series(pi, index=sigma.index, name="pi")


def _combine(pi: np.ndarray, tau_sigma: np.ndarray, P: np.ndarray, Q: np.ndarray, omega_: np.ndarray) -> np.ndarray:
    """μ = Π + τΣP'(PτΣP' + Ω)⁻¹(Q − PΠ), com solve em vez de inversa (RF-MOD-15)."""
    gap = Q - P @ pi
    return pi + tau_sigma @ P.T @ np.linalg.solve(P @ tau_sigma @ P.T + omega_, gap)


def posterior(
    pi: pd.Series,
    views: list[View],
    sigma: pd.DataFrame,
    params: ModelParameters,
) -> pd.Series:
    """Retornos combinados μ_BL. Sem views, devolve Π."""
    _check_sigma(sigma)
    pi_v = _align(pi, sigma, "pi")
    if not views:
        return pd.Series(pi_v, index=sigma.index, name="mu")
    P, Q = pick_matrix(views, list(sigma.index))
    mu = _combine(pi_v, params.tau * sigma.to_numpy(), P, Q, omega(P, sigma, params.tau))
    return pd.Series(mu, index=sigma.index, name="mu")


def optimize(
    mu: pd.Series,
    sigma: pd.DataFrame,
    params: ModelParameters,
    reference_date: date,
    name: str,
    views: Sequence[View] = (),
) -> Portfolio:
    """Maximiza w'μ − (δ/2) w'Σw com soma 1, w >= 0 e w <= max_weight.

    views: as views usadas para chegar a mu; não entram na conta, só ficam registradas na carteira.

    Levanta InfeasibleOptimizationError se não houver solução.
    """
    _check_sigma(sigma)
    m = _align(mu, sigma, "mu")
    S = sigma.to_numpy()
    n, cap_w, d = len(m), params.max_weight, params.delta

    if n * cap_w < 1 - 1e-12:
        raise InfeasibleOptimizationError(
            f"{n} ativos com peso máximo de {cap_w:.0%} somam no máximo {n * cap_w:.0%}; "
            f"são precisos pelo menos {math.ceil(1 / cap_w)} ativos ou um peso máximo maior"
        )

    result = minimize(
        fun=lambda w: -(w @ m - d / 2 * w @ S @ w),
        jac=lambda w: -(m - d * S @ w),
        x0=np.full(n, 1 / n),
        method="SLSQP",
        bounds=[(0.0, cap_w)] * n,
        constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1, "jac": lambda w: np.ones(n)}],
        options={"ftol": 1e-12, "maxiter": 1000},
    )
    if not result.success:
        raise InfeasibleOptimizationError(f"a otimização não convergiu: {result.message}")

    w = np.clip(result.x, 0.0, cap_w)  # tira resíduos numéricos como -1e-13
    return Portfolio(
        weights=pd.Series(w / w.sum(), index=sigma.index, name="weight"),
        reference_date=reference_date,
        name=name,
        strategy=Strategy.BLACK_LITTERMAN,
        parameters=params,
        views=tuple(views),
    )


def pick_matrix(views: list[View], assets: list[str]) -> tuple[np.ndarray, np.ndarray]:
    """Monta P e Q; levanta InvalidViewError se houver views duplicadas ou dependentes.

    Dependentes: uma view é combinação das outras (ex.: A > B, B > C e A > C).
    Sem views, P tem 0 linhas e Q é vazio.
    """
    if not views:
        return np.zeros((0, len(assets))), np.zeros(0)
    P = np.vstack([v.pick_row(assets) for v in views])
    Q = np.array([v.expected_return for v in views], dtype=float)
    if np.linalg.matrix_rank(P) < len(views):
        raise InvalidViewError(
            "views duplicadas ou dependentes: alguma view é combinação das outras; retire uma delas"
        )
    return P, Q


def omega(P: np.ndarray, sigma: pd.DataFrame, tau: float) -> np.ndarray:
    """Incerteza das views pelo método de He-Litterman: diag(P τΣ P')."""
    return np.diag(np.diag(P @ (tau * sigma.to_numpy()) @ P.T))
