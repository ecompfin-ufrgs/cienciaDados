"""CDI pela API SGS do Banco Central (série 12)."""

from __future__ import annotations

from datetime import date

import pandas as pd

from bl.data.provenance import Provenance


def fetch_cdi(start: date, end: date) -> tuple[pd.Series, Provenance]:
    """CDI diário: índice = datas, valores = taxa em decimal ao dia.

    O BCB publica em % ao dia, com vírgula decimal e data dd/mm/aaaa.
    """
    pass
    
#entradas: recebe data inicial e data final nesse formato xx/xx/xxxx
#Saida: arquivo tipo pandas
def coletar_cdi(data_inicio, data_fim):

    url = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados" #talvez passar isso como parametro

    url = f"{url}?formato=json&dataInicial={data_inicio}&dataFinal={data_fim}"

    cdi = pd.read_json(url)

    cdi["data"] = pd.to_datetime(cdi["data"], dayfirst=True)
    cdi["valor"] = cdi["valor"].astype(float) / 100

    cdi = cdi.set_index("data").sort_index()
    cdi = cdi.rename(columns={"valor": "CDI"})

    return cdi
