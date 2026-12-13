"""
Cálculos estatísticos sobre os dados coletados.
Funções puras: recebem tabelas e devolvem tabelas, sem ler arquivos nem acessar a rede.
Formato largo: índice = datas, colunas = tickers.
"""

from __future__ import annotations

import pandas as pd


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


def covariance(returns: pd.DataFrame, periods_per_year: int = 12) -> pd.DataFrame:
    """Matriz de covariância amostral anualizada (Σ), n x n, índice e colunas = tickers.

    Usa só as datas em que todos os ativos têm retorno.
    periods_per_year: 12 para dados mensais (252 para diários).
    Levanta ValueError se o número de datas não for maior que o número de ativos.
    """
    complete = returns.dropna(how="any")
    n_obs, n_assets = complete.shape
    if n_obs <= n_assets:
        raise ValueError(
            f"só {n_obs} datas com todos os {n_assets} ativos; a covariância precisa de mais datas que ativos"
        )
    return complete.cov() * periods_per_year
