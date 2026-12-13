"""Montagem dos objetos do domínio a partir dos dados coletados.

Tudo no formato largo (índice = datas, colunas = tickers), inclusive os market caps.
"""

from __future__ import annotations

from datetime import date, time

import pandas as pd
from bizdays import Calendar

from bl.core import excess_returns, simple_returns
from bl.domain.asset import Asset, AssetClass, PriceSeries
from bl.domain.market import Market


def caps_snapshot(caps: pd.Series, as_of: date) -> pd.DataFrame:
    """Market caps de uma data só (índice = tickers) no formato largo: uma linha, datada de as_of."""
    frame = caps.to_frame(pd.Timestamp(as_of)).T
    frame.index.name = "date"
    frame.columns.name = None
    return frame


def build_asset(
    ticker: str,
    prices: pd.DataFrame,
    market_caps: pd.DataFrame,
    risk_free: pd.Series,
    issuer: str | None = None,
) -> Asset:
    """Cria um Asset (STOCK, B3, BRL, adjusted=True) com as colunas do ticker.

    Preço e market cap: a coluna do ticker, sem as datas vazias (o ativo pode ter começado depois).
    Retorno simples e excesso de retorno: calculados aqui, pelo core.
    Levanta ValueError se o ticker não tiver preço ou market cap.
    """
    if ticker not in prices.columns or prices[ticker].dropna().empty:
        raise ValueError(f"sem preços para {ticker}")
    if ticker not in market_caps.columns or market_caps[ticker].dropna().empty:
        raise ValueError(f"sem market cap para {ticker}")

    price = prices[ticker].dropna()
    returns = simple_returns(price.to_frame())[ticker]
    excess = excess_returns(returns.to_frame(), risk_free)[ticker]

    return Asset(
        ticker=ticker,
        asset_class=AssetClass.STOCK,
        market="B3",
        prices=PriceSeries(series=price, currency="BRL", adjusted=True),
        returns=returns,
        excess_returns=excess,
        market_cap=market_caps[ticker].dropna(),
        issuer=issuer,
    )


def build_market(
    prices: pd.DataFrame,
    market_caps: pd.DataFrame,
    risk_free: pd.Series,
    benchmark: pd.Series,
    reference_date: date,
) -> Market:
    """Cria o Market B3 com um Asset por coluna de prices e o calendário B3 do bizdays.

    Tudo é cortado em reference_date: no backtest, o mercado de uma data
    não pode enxergar preço, CDI ou market cap posteriores a ela.
    """
    cut = pd.Timestamp(reference_date)
    prices = prices[prices.index <= cut]
    market_caps = market_caps[market_caps.index <= cut]
    risk_free = risk_free[risk_free.index <= cut]
    benchmark = benchmark[benchmark.index <= cut]

    universe = {t: build_asset(t, prices, market_caps, risk_free) for t in prices.columns}

    return Market(
        code="B3",
        location="Brasil",
        currency="BRL",
        timezone="America/Sao_Paulo",
        trading_hours=(time(10, 0), time(17, 0)),  # pregão regular do mercado à vista
        calendar=Calendar.load("B3"),
        universe=universe,
        risk_free=risk_free,
        benchmark=benchmark,
    )
