# Implementação CAPM
## Descrição: Este é o arquivo main do projeto de implementação do CAPM na disciplina de Ciência de Dados Aplicada à Finanças
## Autores: Franco Mendes e Rachel Adolpho
## Data: 15/09/2026
## Versão: 0.0.1


import pipeline_clean as pipcl
import mvc_dal as dal
import mvc_model as model


def main():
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
