"""Preços mensais, Ibovespa e market cap pelo yfinance."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import yfinance as yf

from bl.data.errors import SourceError
from bl.data.provenance import Provenance

SOURCE = "yfinance"  # nome da fonte gravado no Provenance
SUFFIX = ".SA"       # sufixo do Yahoo para ativos da B3


def _download_close(symbols: list[str], start: date, end: date) -> pd.DataFrame:
    """Fechamento ajustado de fim de mês, com os símbolos do Yahoo como colunas.
    Ticker inválido não dá erro no yfinance (vem uma coluna só de NaN); aqui vira SourceError.
    """
    try:
        raw = yf.download(
            symbols,
            start=start,
            end=end + timedelta(days=1),
            interval="1mo",
            auto_adjust=True,  # Close já ajustado por proventos
            progress=False,
        )
    except Exception as e:  # falha de rede ou mudança na API do Yahoo
        raise SourceError(f"falha no download do yfinance: {e}") from e

    if raw.empty:
        raise SourceError(f"yfinance não devolveu dados para {symbols} entre {start} e {end}")

    close = raw["Close"]
    if isinstance(close, pd.Series):  # garante DataFrame mesmo com um símbolo só
        close = close.to_frame(symbols[0])

    missing = [s for s in symbols if s not in close.columns or close[s].isna().all()]
    if missing:
        raise SourceError(f"sem dados no yfinance para: {missing}")

    close = close[symbols].copy()  # mesma ordem do pedido
    close.index = pd.DatetimeIndex(close.index).tz_localize(None) + pd.offsets.MonthEnd(0)
    close = close[~close.index.duplicated(keep="last")]

    cutoff = min(end, date.today() - timedelta(days=1))
    close = close[close.index <= pd.Timestamp(cutoff)]
    if close.empty:
        raise SourceError(f"nenhum mês completo entre {start} e {end}")

    close.columns.name = None
    close.index.name = "date"
    return close


def fetch_prices(tickers: list[str], start: date, end: date) -> tuple[pd.DataFrame, Provenance]:
    """Fechamento mensal ajustado por proventos.

    Recebe tickers sem o sufixo .SA. Devolve formato largo:
    índice = último dia de cada mês, colunas = tickers, valores = preço em BRL.
    """
    symbols = [f"{t}{SUFFIX}" for t in tickers]
    prices = _download_close(symbols, start, end)
    prices.columns = prices.columns.str.removesuffix(SUFFIX)
    return prices, Provenance.from_data(SOURCE, prices)


def fetch_benchmark(start: date, end: date, symbol: str = "^BVSP") -> tuple[pd.Series, Provenance]:
    """Ibovespa mensal: índice = último dia de cada mês, valores = pontos."""
    series = _download_close([symbol], start, end)[symbol]
    series.name = symbol
    return series, Provenance.from_data(SOURCE, series)


def fetch_market_caps(tickers: list[str]) -> tuple[pd.Series, Provenance]:
    """Market cap atual de cada ativo: índice = tickers, valores = R$.

    Só o valor de hoje (Ticker.fast_info["marketCap"]), uma requisição por ativo.
    Não serve para o backtest; o histórico virá depois da CVM.
    Atenção: o Yahoo dá o valor da empresa inteira em cada classe (PETR3 e PETR4 iguais).
    """
    caps: dict[str, float] = {}
    missing: list[str] = []
    for t in tickers:
        try:
            cap = yf.Ticker(f"{t}{SUFFIX}").fast_info["marketCap"]
        except Exception:  # ticker inválido: o yfinance levanta erros variados
            cap = None
        if cap is None or pd.isna(cap) or cap <= 0:
            missing.append(t)
        else:
            caps[t] = float(cap)

    if missing:
        raise SourceError(f"sem market cap no yfinance para: {missing}")

    return pd.Series(caps, name="market_cap"), Provenance.snapshot(SOURCE)
