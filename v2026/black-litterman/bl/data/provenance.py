"""Origem de cada dado coletado, informada ao cliente."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone

import pandas as pd


@dataclass(frozen=True)
class Provenance:
    """De onde e quando um dado foi obtido."""

    source: str                # "yfinance" ou "bcb"
    collected_at: datetime     # sempre em UTC
    period_start: date | None  # None em dados só de hoje (market cap)
    period_end: date | None

    @classmethod
    def from_data(cls, source: str, data: pd.DataFrame | pd.Series) -> Provenance:
        """Origem de uma série histórica: o período que de fato veio no índice.

        Pode começar depois do start pedido, se a fonte não tiver dados tão antigos.
        """
        return cls(
            source=source,
            collected_at=datetime.now(timezone.utc),
            period_start=data.index.min().date(),
            period_end=data.index.max().date(),
        )

    @classmethod
    def snapshot(cls, source: str) -> Provenance:
        """Origem de um dado só de hoje, como o market cap atual."""
        return cls(
            source=source,
            collected_at=datetime.now(timezone.utc),
            period_start=None,
            period_end=None,
        )

    @classmethod
    def from_dict(cls, d: dict[str, str | None]) -> Provenance:
        """Inverso de to_dict, usado pelo storage.load."""
        return cls(
            source=d["source"],
            collected_at=datetime.fromisoformat(d["collected_at"]),
            period_start=date.fromisoformat(d["period_start"]) if d["period_start"] is not None else None,
            period_end=date.fromisoformat(d["period_end"]) if d["period_end"] is not None else None,
        )

    def to_dict(self) -> dict[str, str | None]:
        """Formato serializável, usado no snapshot e na API."""
        return {
            "source": self.source,
            "collected_at": self.collected_at.isoformat(),
            "period_start": self.period_start.isoformat() if self.period_start is not None else None,
            "period_end": self.period_end.isoformat() if self.period_end is not None else None,
        }
