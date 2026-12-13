"""CDI mensal pela API SGS do Banco Central (série 4391, CDI acumulado no mês)."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import requests

from bl.data.errors import SourceError
from bl.data.provenance import Provenance

BCB_SOURCE = "bcb"
SGS_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados"
SGS_CDI_MONTHLY = 4391  # CDI acumulado no mês, % ao mês
TIMEOUT = 30            # segundos; a API do BCB às vezes fica sem responder


def fetch_cdi(start: date, end: date) -> tuple[pd.Series, Provenance]:
    """CDI mensal: índice = último dia de cada mês, valores = taxa em decimal ao mês.

    Só meses completos entre start e end (o mês corrente, parcial, fica de fora).
    Levanta SourceError se a API falhar ou não tiver dados no período.
    """
    try:
        response = requests.get(
            SGS_URL.format(code=SGS_CDI_MONTHLY),
            params={
                "formato": "json",
                "dataInicial": start.strftime("%d/%m/%Y"),
                "dataFinal": end.strftime("%d/%m/%Y"),
            },
            timeout=TIMEOUT,
        )
    except requests.RequestException as e:  # sem rede, tempo esgotado etc.
        raise SourceError(f"falha ao acessar a API do BCB: {e}") from e

    if response.status_code == 404:
        raise SourceError(f"BCB sem CDI entre {start} e {end}")
    if not response.ok:
        raise SourceError(f"API do BCB respondeu {response.status_code}: {response.text[:200]}")

    rows = response.json()
    if not rows:
        raise SourceError(f"BCB sem CDI entre {start} e {end}")

    cdi = pd.Series(
        [float(r["valor"]) / 100 for r in rows],
        index=pd.to_datetime([r["data"] for r in rows], format="%d/%m/%Y") + pd.offsets.MonthEnd(0),
        name="cdi",
    )
    cdi.index.name = "date"

    cutoff = min(end, date.today() - timedelta(days=1))
    cdi = cdi[cdi.index <= pd.Timestamp(cutoff)]
    if cdi.empty:
        raise SourceError(f"nenhum mês completo de CDI entre {start} e {end}")

    return cdi, Provenance.from_data(BCB_SOURCE, cdi)
