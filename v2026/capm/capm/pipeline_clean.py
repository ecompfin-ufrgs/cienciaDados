


"""
Módulo pipeline_clean versão 0.0.2 
Autor: Franco Mendes de Souza
Data: 13/12/2026
"""

import numpy as np
import datetime


def clean_types_numeric_variables(data):
    testar_tipo = np.frompyfunc(lambda x: isinstance(x, (int, float, np.int64, np.float64)), 1, 1)
    dados_filtrados = data
    for i in range(4):
        mascara = testar_tipo(dados_filtrados[:, i]).astype(bool)
        dados_filtrados = dados_filtrados[mascara, :]
    return dados_filtrados

def clean_types_ticker(data):
    testar_tipo = np.frompyfunc(lambda x: isinstance(x, str), 1, 1)
    mascara = testar_tipo(data[:, 4]).astype(bool)
    dados_filtrados = data[mascara, :]
    return dados_filtrados

def clean_types_dates(data):
    testar_tipo = np.frompyfunc(lambda x: isinstance(x, datetime.date), 1, 1)
    mascara = testar_tipo(data[:, 5]).astype(bool)
    dados_filtrados = data[mascara, :]
    return dados_filtrados

def clean_na(data):
    """
    Esta função remove dados no formato numpy.nan, enquanto dados no formato None são automaticamente removidos pela
    função anterior. As funções anteriores removem os numpy.nan das colunas de strings e datetime.
    """
    testar_na = np.frompyfunc(lambda x: np.isnan(x), 1, 1)
    dados_filtrados = data
    for i in range(4):
        mascara = ~testar_na(dados_filtrados[:, i]).astype(bool)
        dados_filtrados = dados_filtrados[mascara, :]
    return dados_filtrados

def upper(data):
    """
    Esta função converte as strings na coluna de tickers para maiúscila, para pradonizar a formatação e evitar erros de compatibilidade posterior.
    """
    standard_data = data

    standard_data[:, 4] = np.char.upper(standard_data[:,4].astype(str))
    return standard_data

def clean_repeat(data):
    aux = []
    for i in range(len(data)):
        for j in range(i + 1, len(data)):
            if data[i, 4] == data[j, 4] and data[i, 5] == data[j, 5]:
                aux.append(j)

    dados_filtrados = np.delete(data, aux, axis=0)
    return dados_filtrados

# A função abaixo foi utiizada na fase de testes, e deve ser removida após a conclusao do programa

def save_matrix(data):
    with open('dados.csv', 'w') as dados:
        dados.write('Open_price, taxa_ativo, taxa_ibov, taxa_cdi, ticker, data\n')
        for i in range(len(data)):
            linha = ','.join(str(valor) for valor in data[i])
            dados.write(f'{linha}\n')
