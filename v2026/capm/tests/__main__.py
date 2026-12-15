


import pipeline_clean_002 as pipcl
import mvc_dal as dal
import mvc_model as model

# As linhas abaixo devem ser removidas após concluídos os testes

import numpy as np
import datetime


teste = np.array([
    [1, 2, 3, 12, 'ABEV3', datetime.date(2025,12, 6)],
    [1, 2, 3, 12, 'ABEV3', datetime.date(2025,12, 6)],
    [4, 5, 6, np.nan, 'ABEV3', datetime.date(2025,12, 5)],
    [4, 8, 9, 12, 'VALE4', 'teste'],
    [5, 5, 'teste', 12, 'ABEV3', datetime.date(2025,12, 5)],
    [5, 5, 5, 12, 25, np.nan],
    [1, 1, 1, 12, 15 , datetime.date(2025,12, 5)],
    ['teste', 1, 1, 12, 'ABEV3', datetime.date(2025,12, 5)],
    [np.nan, 1, 1, 12, 'VALE4', datetime.date(2025,12, 5)],
    [2, 1, 1, 12, 'ABEV3', datetime.date(2024,12, 5)],
    [5, 1, 1, 12, 'PETR3', datetime.date(2025,11, 5)],
    [5, 1, 1, 12, 'PETR3', datetime.date(2025,12, 5)],
    [3, 1, 1, 'teste', 'VALE4', datetime.date(2025,12, 5)],
    [15, 1, 1, 12, np.nan, datetime.date(2025,12, 5)],
    [6, 1, 1, 12, 'PETR3', datetime.date(2025,12, 8)],
    [8, 1, 1, 12, 'ABEV3', datetime.date(2025,12, 8)],
    [9, 1, np.nan, 12, 'PETR3', datetime.date(2025,12, 5)],
    [51, np.nan, 1, 12, 'VALE3', datetime.date(2025,12, 8)],
    [74, 1, 1, 12, 'ABEV3', datetime.date(2025,3, 5)],
    [9, 1, 1, 12, 'abev3', datetime.date(2025,12, 5)],
    [2, 'teste', 1, 12, 'ABEV3', datetime.date(2025,12, 5)]
], dtype = object)

# aqui termina o que deve ser excluído após concluídos os testes

def main(teste):
    dados = teste # essa linha será substituída pelos dados brutos recebidos através do script SQL.
    data_processed = pipcl.clean_repeat(
        pipcl.upper(
            pipcl.clean_na(
                pipcl.clean_types_dates(
                    pipcl.clean_types_ticker(
                        pipcl.clean_types_numeric_variables(
                            dados
                        )
                    )
                )
            )
        )
    )
    ticker = input('Informe o código do ativo: \n').upper()
    if not(ticker in data_processed[:, 4]):
        return print("Código inválido, tente novmente") # esse if é o teste de validação do ticker, e deve ser encapsulado em um painel
    data_selected_asset = dal.retrive(data_processed, ticker)
    position_current_date = model.position(data_selected_asset)
    current_price = model.current_price(data_selected_asset, position_current_date)
    ativo = model.ativo(ticker = ticker, ri = data_selected_asset[:,1], rm = data_selected_asset[:,2], rf = data_selected_asset[:,3], position = position_current_date, current_price = current_price)
    print(f"O alfa do ativo é {ativo.alfa()}") # esses prints são, na verdade, a saída do programa quando o ticker é válido. Devem ser encapsulados em um painel
    print(f"O beta do ativo é {ativo.beta()}")
    print(f"O preço estimado do ativo é {ativo.price()}")


if __name__ == '__main__':
    main(teste)
