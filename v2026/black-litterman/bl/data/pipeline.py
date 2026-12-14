"""Orquestração da coleta: extract -> validate -> save.

SOURCES diz, para cada conjunto, quais fontes tentar e em que ordem.
Uma fonte que falha, ou que entrega dado inválido, levanta SourceError;
o pipeline registra no log e tenta a próxima. O pipeline sempre baixa de novo:
ler o que já foi gravado é com storage.load. Exceção: o CDI (USE_LAST_SAVED)
volta para o último dado gravado quando todas as fontes falham.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pandas as pd

from bl.data.bcb import fetch_cdi
from bl.data.errors import DataUnavailableError, SourceError
from bl.data.provenance import Provenance
from bl.data.storage import DATA_DIR, exists, load, save
from bl.data.yahoo import fetch_benchmark, fetch_market_caps, fetch_prices

logger = logging.getLogger(__name__)

# conjunto -> fontes, na ordem em que são tentadas
SOURCES: dict[str, list[Callable[..., tuple[pd.DataFrame | pd.Series, Provenance]]]] = {
    "prices": [fetch_prices],
    "benchmark": [fetch_benchmark],
    "market_caps": [fetch_market_caps],
    "cdi": [fetch_cdi],
}

# conjuntos indexados por data (os outros, como market_caps, são indexados por ticker)
TIME_SERIES = {"prices", "benchmark", "cdi"}
# conjuntos que não podem ter valor <= 0 (o CDI pode, em tese, ser zero)
POSITIVE = {"prices", "benchmark", "market_caps"}
# conjuntos que, se todas as fontes falharem, usam o último dado gravado (a API do BCB cai com frequência)
USE_LAST_SAVED = {"cdi"}


def _validate(dataset: str, data: pd.DataFrame | pd.Series) -> None:
    """Confere o dado de uma fonte; levanta SourceError se não servir.

    Vazio, coluna toda vazia, valor infinito ou valor <= 0 onde não pode;
    nas séries de tempo, datas fora de ordem, repetidas ou fora do fim do mês.
    """
    frame = data.to_frame() if isinstance(data, pd.Series) else data
    if frame.empty:
        raise SourceError(f"{dataset}: vazio")

    empty_cols = [c for c in frame.columns if frame[c].isna().all()]
    if empty_cols:
        raise SourceError(f"{dataset}: colunas sem nenhum valor: {empty_cols}")

    if frame.isin([float("inf"), float("-inf")]).any().any():
        raise SourceError(f"{dataset}: valores infinitos")
    if dataset in POSITIVE and (frame <= 0).any().any():
        raise SourceError(f"{dataset}: valores <= 0")

    if dataset in TIME_SERIES:
        index = frame.index
        if not isinstance(index, pd.DatetimeIndex):
            raise SourceError(f"{dataset}: índice não é de datas")
        if not index.is_monotonic_increasing or index.has_duplicates:
            raise SourceError(f"{dataset}: datas fora de ordem ou repetidas")
        if not index.is_month_end.all():
            raise SourceError(f"{dataset}: datas fora do fim do mês")


def run_dataset(
    dataset: str,
    directory: Path = DATA_DIR,
    **params: Any,
) -> tuple[pd.DataFrame | pd.Series, Provenance]:
    """Coleta um conjunto de dados, tentando as fontes de SOURCES em ordem.

    params vão direto para a função da fonte (ex.: tickers, start, end).
    Uma fonte que falha (SourceError) é registrada no log e a próxima é tentada.
    O dado aceito é gravado pelo storage em directory/<dataset>.parquet.
    Se todas falharem e o conjunto estiver em USE_LAST_SAVED, usa o último dado gravado
    em directory, com aviso no log; o Provenance gravado diz de quando ele é.
    Levanta DataUnavailableError se nenhuma fonte entregar o dado (e não houver dado gravado a usar).
    """
    if dataset not in SOURCES:
        raise ValueError(f"conjunto desconhecido: {dataset!r}; conhecidos: {sorted(SOURCES)}")

    failures: list[str] = []
    for fetch in SOURCES[dataset]:
        try:
            data, provenance = fetch(**params)   # extract
            _validate(dataset, data)             # validate
        except SourceError as e:
            logger.warning("%s: fonte %s falhou: %s", dataset, fetch.__name__, e)
            failures.append(f"{fetch.__name__}: {e}")
            continue
        save(data, dataset, provenance, directory)  # save
        logger.info("%s: %s gravado (%s)", dataset, fetch.__name__, provenance.to_dict())
        return data, provenance

    if dataset in USE_LAST_SAVED and exists(dataset, directory):
        data, provenance = load(dataset, directory)
        logger.warning("%s: todas as fontes falharam; usando o último dado gravado (%s)",
                       dataset, provenance.to_dict())
        return data, provenance

    raise DataUnavailableError(f"{dataset}: nenhuma fonte entregou o dado ({'; '.join(failures)})")


def run_all(
    params: dict[str, dict[str, Any]],
    directory: Path = DATA_DIR,
) -> dict[str, Provenance]:
    """Roda run_dataset para cada conjunto; devolve a origem de cada um.

    params: conjunto -> parâmetros da fonte, ex. {"cdi": {"start": ..., "end": ...}}.
    Para no primeiro conjunto que ficar sem dado (DataUnavailableError):
    um snapshot incompleto não serve para o modelo.
    """
    return {
        dataset: run_dataset(dataset, directory, **dataset_params)[1]
        for dataset, dataset_params in params.items()
    }
