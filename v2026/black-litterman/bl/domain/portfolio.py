"""Carteira e estratégias de construção."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from enum import Enum
from uuid import uuid4

import numpy as np
import pandas as pd

from bl.domain.errors import InvalidPortfolioError
from bl.domain.parameters import ModelParameters
from bl.domain.views import View, view_from_dict

WEIGHT_TOLERANCE = 1e-6  # o otimizador às vezes devolve −1e-12 no lugar de 0


class Strategy(Enum):
    """Estratégias de construção de carteira."""

    MARKET = "market"
    BLACK_LITTERMAN = "black-litterman"
    EQUAL_WEIGHT = "equal-weight"


@dataclass(frozen=True, eq=False)
class Portfolio:
    """Ativos com seus pesos em uma data.

    É uma entidade: igualdade e hash usam só o id.
    Regras: pesos somam 1 (tolerância 1e-6), não negativos, sem tickers repetidos;
    as views (as usadas na carteira BL) citam só ativos da carteira.
    Contas em numpy, na ordem de sigma.index (ou de mu.index) (A-23).
    """

    weights: pd.Series                        # índice: ticker; valores: peso
    reference_date: date
    name: str                                 # "BL top 10 - mai/2026"
    strategy: Strategy | None = None          # None = informada à mão
    parameters: ModelParameters | None = None
    views: tuple[View, ...] = ()              # views usadas na carteira BL; () na de mercado
    id: str = field(default_factory=lambda: uuid4().hex)

    def __post_init__(self) -> None:
        object.__setattr__(self, "views", tuple(self.views))  # aceita lista; guarda tupla (imutável)
        self.validate()

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Portfolio) and self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)

    def validate(self) -> None:
        """Levanta InvalidPortfolioError se as regras não forem atendidas."""
        w = self.weights
        if w.empty or w.isna().any():
            raise InvalidPortfolioError("carteira sem ativos ou com peso vazio")
        if w.index.has_duplicates:
            raise InvalidPortfolioError("tickers repetidos")
        if (w < -WEIGHT_TOLERANCE).any():
            raise InvalidPortfolioError("pesos negativos")
        if abs(w.sum() - 1) > WEIGHT_TOLERANCE:
            raise InvalidPortfolioError(f"pesos somam {w.sum():.6f}, e não 1")
        for v in self.views:
            v.validate(list(w.index))  # InvalidViewError se a view citar ativo fora da carteira

    def _check_tickers(self, index: pd.Index) -> None:
        missing = self.weights.index.difference(index)
        if len(missing) > 0:
            raise InvalidPortfolioError(f"faltam os ativos {list(missing)}")

    def expected_return(self, mu: pd.Series) -> float:
        """Retorno esperado w'μ; mu indexado por ticker."""
        self._check_tickers(mu.index)
        tickers = mu.index[mu.index.isin(self.weights.index)]  # ordem de mu.index
        w = self.weights.loc[tickers].to_numpy()
        m = mu.loc[tickers].to_numpy()
        return float(w @ m)

    def volatility(self, sigma: pd.DataFrame) -> float:
        """Volatilidade √(w'Σw); sigma indexado por ticker."""
        self._check_tickers(sigma.index)
        tickers = sigma.index[sigma.index.isin(self.weights.index)]  # ordem de sigma.index (A-23)
        w = self.weights.loc[tickers].to_numpy()
        s = sigma.loc[tickers, tickers].to_numpy()
        return float(np.sqrt(w @ s @ w))

    def compare(self, other: Portfolio) -> pd.DataFrame:
        """Pesos das duas carteiras lado a lado e a diferença (esta − outra).

        Ativo que só está numa das carteiras tem peso 0 na outra.
        """
        table = pd.DataFrame({"esta": self.weights, "outra": other.weights}).fillna(0.0)
        table["diferença"] = table["esta"] - table["outra"]
        return table

    def to_dict(self) -> dict:
        """Dicionário pronto para JSON; from_dict faz o caminho de volta."""
        return {
            "id": self.id,
            "name": self.name,
            "reference_date": self.reference_date.isoformat(),
            "strategy": self.strategy.value if self.strategy else None,
            "parameters": asdict(self.parameters) if self.parameters else None,
            "weights": {t: float(w) for t, w in self.weights.items()},
            "views": [v.to_dict() for v in self.views],
        }

    @classmethod
    def from_dict(cls, d: dict) -> Portfolio:
        """Recria a carteira de to_dict, com o mesmo id (é a mesma carteira)."""
        return cls(
            weights=pd.Series(d["weights"], dtype=float),
            reference_date=date.fromisoformat(d["reference_date"]),
            name=d["name"],
            strategy=Strategy(d["strategy"]) if d["strategy"] else None,
            parameters=ModelParameters(**d["parameters"]) if d["parameters"] else None,
            views=tuple(view_from_dict(v) for v in d.get("views", [])),  # gravadas antes das views: sem a chave
            id=d["id"],
        )
