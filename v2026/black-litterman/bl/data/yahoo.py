"""Preços mensais, Ibovespa e market cap pelo yfinance."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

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


def _last_month_end(as_of: date) -> pd.Timestamp:
    """Último fim de mês completo até as_of; um mês só está completo depois do seu último dia."""
    d = min(as_of, date.today() - timedelta(days=1))
    return pd.Timestamp(d) + pd.Timedelta(days=1) - pd.offsets.MonthEnd(1)


def fetch_market_caps(tickers: list[str], as_of: date) -> tuple[pd.Series, Provenance]:
    """Market cap de cada ativo no último dia do mês completo até as_of: ações × fechamento.

    Fechamento: último pregão do mês, sem ajuste por proventos (o Close do yfinance já vem
    na base de desdobramentos atual). Ações: quantidade atual (fast_info["shares"]), na mesma base.
    É a mesma conta do marketCap do Yahoo (shares × último preço), só que com o preço do fim do mês.
    Para meses antigos a quantidade de ações pode ter mudado; o histórico virá da CVM.
    Atenção: o Yahoo usa a quantidade da empresa inteira em cada classe (PETR3 e PETR4).
    """
    month_end = _last_month_end(as_of)
    symbols = [f"{t}{SUFFIX}" for t in tickers]
    try:
        raw = yf.download(
            symbols,
            start=month_end.replace(day=1).date(),
            end=(month_end + pd.Timedelta(days=1)).date(),
            interval="1d",
            auto_adjust=False,  # Close sem ajuste por proventos
            progress=False,
        )
    except Exception as e:  # falha de rede ou mudança na API do Yahoo
        raise SourceError(f"falha no download do yfinance: {e}") from e
    if raw.empty:
        raise SourceError(f"yfinance não devolveu preços para {symbols} em {month_end.date():%m/%Y}")

    close = raw["Close"]
    if isinstance(close, pd.Series):  # garante DataFrame mesmo com um símbolo só
        close = close.to_frame(symbols[0])
    last_close = close.ffill().iloc[-1]  # último pregão do mês de cada ativo

    caps: dict[str, float] = {}
    missing: list[str] = []
    for t, s in zip(tickers, symbols):
        try:
            shares = yf.Ticker(s).fast_info["shares"]
        except Exception:  # ticker inválido: o yfinance levanta erros variados
            shares = None
        price = last_close.get(s)
        if shares is None or price is None or pd.isna(shares) or pd.isna(price) or shares <= 0:
            missing.append(t)
        else:
            caps[t] = float(shares) * float(price)

    if missing:
        raise SourceError(f"sem market cap no yfinance para: {missing}")

    d = month_end.date()
    return pd.Series(caps, name="market_cap"), Provenance(SOURCE, datetime.now(timezone.utc), d, d)
