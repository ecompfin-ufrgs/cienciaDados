

"""
Vesão 001 do módulo mvc_dal
"""

import numpy as np

def retrive(data, ticker):
    mascara = data[:, 4] == ticker
    dados_filtrados = data[mascara, :]
    return dados_filtrados
