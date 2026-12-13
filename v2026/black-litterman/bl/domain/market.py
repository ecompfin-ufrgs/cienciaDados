"""Mercado onde os ativos são negociados."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, time

import pandas as pd
from bizdays import Calendar

from bl.domain.asset import Asset
from bl.domain.errors import InvalidAssetError, InvalidMarketError
from bl.domain.portfolio import Portfolio, Strategy


@dataclass(frozen=True)
class Market:
    """Mercado de negociação.

    Regras: todo Asset do universe tem market cap > 0; cada chave do universe é o ticker do Asset.
    """

    code: str                          # "B3"
    location: str                      # "Brasil"
    currency: str                      # "BRL"
    timezone: str                      # "America/Sao_Paulo"
    trading_hours: tuple[time, time]   # (abertura, fechamento)
    calendar: Calendar                 # Calendar.load("B3")
    universe: Mapping[str, Asset]      # ticker -> Asset
    risk_free: pd.Series               # índice: datas; valores: taxa ao mês
    benchmark: pd.Series               # índice: datas; valores: Ibovespa

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        """Levanta InvalidMarketError se as regras não forem atendidas."""
        for ticker, asset in self.universe.items():
            if ticker != asset.ticker:
                raise InvalidMarketError(f"chave {ticker!r} aponta para o ativo {asset.ticker!r}")
            cap = asset.market_cap
            if cap.empty or (cap <= 0).any():
                raise InvalidMarketError(f"{ticker}: market cap vazio ou não positivo")

    def find_asset(self, ticker: str) -> Asset:
        """Ativo pelo ticker; levanta InvalidAssetError se não existir."""
        try:
            return self.universe[ticker]
        except KeyError:
            raise InvalidAssetError(f"{ticker} não está no mercado {self.code}") from None

    def list_assets(self) -> list[Asset]:
        """Ativos do universo, em ordem de ticker."""
        return [self.universe[t] for t in sorted(self.universe)]

    def market_portfolio(self, reference_date: date) -> Portfolio:
        """Carteira de mercado: pesos proporcionais ao market cap de cada Asset.

        Usa o último market cap de cada ativo até reference_date.
        """
        caps = pd.Series({a.ticker: a.market_cap_at(reference_date) for a in self.list_assets()})
        return Portfolio(
            weights=caps / caps.sum(),
            reference_date=reference_date,
            name=f"Mercado {self.code} - {reference_date:%m/%Y}",
            strategy=Strategy.MARKET,
        )
