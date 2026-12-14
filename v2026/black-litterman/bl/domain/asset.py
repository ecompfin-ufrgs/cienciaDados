"""Ativo e seus objetos auxiliares."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from enum import Enum

import pandas as pd

from bl.domain.errors import InvalidAssetError

TICKER_PATTERN = re.compile(r"[A-Z][A-Z0-9]{3}\d{1,2}")  # B3: 4 caracteres (o 1º letra) + 1 ou 2 dígitos (PETR4, TAEE11, B3SA3)


class AssetClass(Enum):
    """Classes de ativo. Na primeira versão, só STOCK é usada."""

    STOCK = "stock"
    ETF = "etf"
    BOND = "bond"
    CURRENCY = "currency"
    CRYPTO = "crypto"


@dataclass(frozen=True)
class PriceSeries:
    """Histórico de preços de um ativo.

    Regras: índice de datas, ordenado e sem repetição; sem preços vazios; preços maiores que zero.
    """

    series: pd.Series  # índice: DatetimeIndex; valores: preço
    currency: str      # "BRL"
    adjusted: bool     # ajustado por proventos?

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        """Levanta InvalidAssetError se as regras não forem atendidas."""
        s = self.series
        if not isinstance(s.index, pd.DatetimeIndex):
            raise InvalidAssetError("o índice dos preços deve ser de datas")
        if s.empty:
            raise InvalidAssetError("série de preços vazia")
        if s.isna().any():
            raise InvalidAssetError("série de preços com valores vazios")
        if not s.index.is_monotonic_increasing or s.index.has_duplicates:
            raise InvalidAssetError("datas dos preços fora de ordem ou repetidas")
        if (s <= 0).any():
            raise InvalidAssetError("preços devem ser maiores que zero")

    def price_at(self, d: date) -> float:
        """Último preço conhecido até a data d.

        Levanta InvalidAssetError se a série começar depois de d.
        """
        known = self.series[self.series.index <= pd.Timestamp(d)]
        if known.empty:
            raise InvalidAssetError(f"sem preço até {d}; a série começa em {self.series.index[0].date()}")
        return float(known.iloc[-1])

    def slice(self, start: date, end: date) -> PriceSeries:
        """Nova série com o período [start, end]; a original não muda."""
        idx = self.series.index
        part = self.series[(idx >= pd.Timestamp(start)) & (idx <= pd.Timestamp(end))]
        return PriceSeries(series=part, currency=self.currency, adjusted=self.adjusted)


@dataclass(frozen=True)
class Asset:
    """Ativo negociado em um mercado. A identidade é o ticker.

    Igualdade e hash usam só o ticker, o que permite usar o Asset como chave.
    As séries são mensais, com o índice no último dia de cada mês.
    """

    ticker: str                                                    # "PETR4"
    asset_class: AssetClass = field(compare=False)
    market: str = field(compare=False)                             # "B3"
    prices: PriceSeries = field(compare=False, repr=False)
    returns: pd.Series = field(compare=False, repr=False)          # retorno simples
    excess_returns: pd.Series = field(compare=False, repr=False)   # retorno − CDI
    market_cap: pd.Series = field(compare=False, repr=False)       # índice: datas; valores: R$
    issuer: str | None = field(default=None, compare=False)        # "Petrobras"

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        """Levanta InvalidAssetError se as regras não forem atendidas.

        Regras: ticker no formato da B3 (4 caracteres, o primeiro letra, + 1 ou 2 dígitos); retorno e excesso de retorno
        nas mesmas datas, todas com preço; market cap não vazio e maior que zero.
        """
        if not TICKER_PATTERN.fullmatch(self.ticker):
            raise InvalidAssetError(f"ticker fora do formato da B3: {self.ticker!r}")
        if not self.returns.index.equals(self.excess_returns.index):
            raise InvalidAssetError(f"{self.ticker}: retorno e excesso de retorno com datas diferentes")
        if not self.returns.index.isin(self.prices.series.index).all():
            raise InvalidAssetError(f"{self.ticker}: há retornos em datas sem preço")
        cap = self.market_cap
        if cap.empty or cap.isna().any() or (cap <= 0).any():
            raise InvalidAssetError(f"{self.ticker}: market cap vazio ou não positivo")

    def price_at(self, d: date) -> float:
        """Último preço conhecido até a data d."""
        return self.prices.price_at(d)

    def market_cap_at(self, d: date) -> float:
        """Último market cap conhecido até a data d.

        Levanta InvalidAssetError se não houver market cap até d.
        """
        known = self.market_cap[self.market_cap.index <= pd.Timestamp(d)]
        if known.empty:
            raise InvalidAssetError(f"{self.ticker}: sem market cap até {d}")
        return float(known.iloc[-1])

    def mean_excess_return(self, periods_per_year: int = 12) -> float:
        """Média do excesso de retorno, anualizada (média mensal × 12)."""
        return float(self.excess_returns.mean() * periods_per_year)
