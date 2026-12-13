"""Views do investidor, em retorno anual acima do CDI."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import numpy as np

from bl.domain.errors import InvalidViewError


@dataclass(frozen=True)
class View(ABC):
    """Opinião sobre o retorno de ativos. Refere-se aos ativos pelo ticker."""

    expected_return: float  # decimal: 0.05 = 5% a.a. acima do CDI

    @abstractmethod
    def pick_row(self, assets: list[str]) -> np.ndarray:
        """Linha da matriz P na ordem de assets."""

    @abstractmethod
    def validate(self, assets: list[str]) -> None:
        """Levanta InvalidViewError se algum ativo da view não estiver em assets."""


def _require(assets: list[str], *tickers: str) -> None:
    """Levanta InvalidViewError se algum ticker não estiver em assets."""
    missing = [t for t in tickers if t not in assets]
    if missing:
        raise InvalidViewError(f"view com ativos fora da carteira: {missing}")


@dataclass(frozen=True)
class AbsoluteView(View):
    """Ex.: 'PETR4 renderá 5% a.a. acima do CDI'."""

    asset: str

    def pick_row(self, assets: list[str]) -> np.ndarray:
        """1 na posição do ativo, 0 nas demais."""
        self.validate(assets)
        row = np.zeros(len(assets))
        row[assets.index(self.asset)] = 1.0
        return row

    def validate(self, assets: list[str]) -> None:
        _require(assets, self.asset)


@dataclass(frozen=True)
class RelativeView(View):
    """Ex.: 'VALE3 superará ITUB4 em 2% a.a.'."""

    long_asset: str
    short_asset: str

    def pick_row(self, assets: list[str]) -> np.ndarray:
        """1 no ativo comprado, -1 no vendido, 0 nos demais."""
        self.validate(assets)
        row = np.zeros(len(assets))
        row[assets.index(self.long_asset)] = 1.0
        row[assets.index(self.short_asset)] = -1.0
        return row

    def validate(self, assets: list[str]) -> None:
        """Também exige long_asset diferente de short_asset."""
        if self.long_asset == self.short_asset:
            raise InvalidViewError(f"view relativa com o mesmo ativo dos dois lados: {self.long_asset}")
        _require(assets, self.long_asset, self.short_asset)
