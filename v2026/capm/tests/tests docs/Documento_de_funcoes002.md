

# Versão 002 do documento de funções e métodos

# Documento de funcoes e métodos

## Módulo pipeline_clean

1. clean_types_numeric_variables(): [Esta função faz a verificação, nas primeiras quatro colunas dos dados (que espera-se serem variáveis numericas), se os dados são do tipo numérico](Documento_de_algoritmo.md)
2. clean_types_ticker(): [Esta função faz a verificação, na coluna dos tickers (que espera-se serem strings), se os dados são do tipo string](Documento_de_algoritmo.md)
3. clean_types_dates(): [Esta função faz a verificação, na coluna das datas (que espera-se serem variáveis do tipo data), se os dados são do tipo adequado](Documento_de_algoritmo.md)
4. clean_na(): [Esta função remove os dados faltantes de todas as variáveis](Documento_de_algoritmo.md)
5. upper(): [Esta função transforma todas as strings da coluna de tickers em maiúsculo, padronizando a variável ticker](Documento_de_algoritmo.md)
6. clean_repeat(): [Esta função remove as observações repetidas, considerando como critério duas observações terem o mesmo ticker e a mesma data](Documento_de_algoritmo.md)

## Módulo mvc_dal

1. retrive(): [Esta função recebe como entradas a base de dados (já pré-processada) e um ticker, e retorna uma outra base de dados filtrada pelo ticker, ou seja, ela retorna apenas os dados do ativo selecionado](Documento_de_algoritmo.md)

## Módulo mvc_model

Classe Ativo: Esta classe define um objeto para o ativo específico cujos cálculos se deseja efetuar, e que receberá os atributos necessários para efetuar os cálculos descritos no documento de requisitos. Conterá os seguintes atributos e métodos:

### Atributos

1. ticker: Código do ativo informado pelo usuário
2. ri: lista com as variações diárias do preço do ativo
3. rm: lista com as variações diárias do índice de mercado
4. rf: lista com as taxas livres de rísco
5. position: a posição onde estão os dados mais recentes
6. current_price: o preço mais recente do ativo

### Métodos

1. estimation(): [Este método faz a estimação do modelo econométrico descrito no documento de requisitos](Documento_de_algoritmo.md)
2. alfa(): [Este método invoca o método estimation e seleciona o valor do alfa](Documento_de_algoritmo.md)
3. beta(): [Este método invoca o método estimation e seleciona o valor do beta](Documento_de_algoritmo.md)
4. price(): [Este método utiliza os métodos e atributos anteriores para calcular o preço estimado do ativo](Documento_de_algoritmo.md)

Funções: Complementam o módulo as seguintes funções

1. position(): [Esta função retorna um número inteiro que consiste na linha onde estão os dados atuais do ativo selecionado, como preço atual. Serve para ajudar a definir o objeto ativo](Documento_de_algoritmo.md)
2. current_price(): [Esta função retorna o preço atual do ativo. Serve para ajudar a definir o objeto ativo](Documento_de_algoritmo.md)
3. risk_return(): [Esta função retorna o rísco e o retorno da carteira ótimo](Documento_de_algoritmo.md)