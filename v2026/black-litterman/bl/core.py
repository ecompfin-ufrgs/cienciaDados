"""
Cálculos estatísticos sobre os dados coletados.
Funções puras: recebem tabelas e devolvem tabelas, sem ler arquivos nem acessar a rede.
Formato largo: índice = datas, colunas = tickers.
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

COND_WARNING = 1e6  # número de condição acima disso gera alerta de mau condicionamento


def simple_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Retorno simples p_t / p_{t-1} − 1 de cada ativo; a primeira data sai.

    Não preenche buracos: um preço faltando gera retorno NaN, em vez de um retorno inventado.
    """
    return prices.pct_change(fill_method=None).iloc[1:]


def excess_returns(returns: pd.DataFrame, risk_free: pd.Series) -> pd.DataFrame:
    """Retorno de cada ativo menos o CDI da mesma data.

    risk_free: índice = datas, valores = taxa no mesmo período dos retornos (decimal ao mês).
    Levanta ValueError se faltar CDI em alguma data dos retornos, em vez de encurtar a série calado.
    """
    missing = returns.index.difference(risk_free.index)
    if len(missing) > 0:
        raise ValueError(f"sem CDI para {len(missing)} datas, a primeira {missing[0].date()}")
    return returns.sub(risk_free.loc[returns.index], axis=0)


def _nearest_psd(S: np.ndarray) -> np.ndarray:
    """Matriz PSD mais próxima de S simétrica: autovalores negativos viram 0."""
    eigvals, eigvecs = np.linalg.eigh(S)
    S_psd = eigvecs @ np.diag(np.clip(eigvals, 0.0, None)) @ eigvecs.T
    return (S_psd + S_psd.T) / 2


def covariance(returns: pd.DataFrame, periods_per_year: int = 12) -> pd.DataFrame:
    """Matriz de covariância amostral anualizada (Σ), n x n, índice e colunas = tickers.

    Usa só as datas em que todos os ativos têm retorno.
    periods_per_year: 12 para dados mensais (252 para diários).
    Garante Σ simétrica e PSD e registra o número de condição no log (RF-TRA-06).
    Levanta ValueError se o número de datas não for maior que o número de ativos.
    """
    complete = returns.dropna(how="any")
    n_obs, n_assets = complete.shape
    if n_obs <= n_assets:
        raise ValueError(
            f"só {n_obs} datas com todos os {n_assets} ativos; a covariância precisa de mais datas que ativos"
        )

    X = complete.to_numpy(dtype=float)
    S = np.atleast_2d(np.cov(X, rowvar=False)) * periods_per_year
    S = (S + S.T) / 2  # simétrica exata

    eigvals = np.linalg.eigvalsh(S)
    if eigvals.min() < 0:
        logger.warning("Σ com autovalor negativo (%.2e); trocada pela PSD mais próxima", eigvals.min())
        S = _nearest_psd(S)
        eigvals = np.linalg.eigvalsh(S)

    cond = eigvals.max() / eigvals.min() if eigvals.min() > 0 else np.inf
    logger.info("número de condição de Σ: %.1f", cond)
    if cond > COND_WARNING:
        logger.warning("Σ mal condicionada: número de condição %.2e", cond)

    return pd.DataFrame(S, index=complete.columns, columns=complete.columns)
