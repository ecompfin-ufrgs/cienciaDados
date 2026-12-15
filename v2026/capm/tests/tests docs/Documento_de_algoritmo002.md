

# Versão 002 do documento de algoritmos

# Documento de projetos de algoritmo

## Módulo pipeline_clean

### clean_types_numeric_variables():

Essa função filtra os dados vetorialmente em três etapas: primeiro, define uma função de teste, que verifica se um valor é do tipo numérido; segundo, utiliza essa função para produzir uma máscara booleana dos dados que se deseja filtrar; terceiro, filtra os dados utilizando a máscara booleana. Os passos dois e três são iterados 4 vezes, filtrando as variáveis numéricas da base de dados.

### clean_types_ticker():

Esta função filtra dos dados vetorialmente da mesma forma que a função anterior. As únicas diferenças são que a função inicial verifica se um valor é do tipo string e a filtragem não é iterada várias vezes, mas apenas executada uma vez sobre a coluna dos tickers.

### clean_types_dates():

Esta função filtra dos dados vetorialmente da mesma forma que a função anterior. As únicas diferenças são que a função inicial verifica se um valor é do tipo datetime.date e a filtragem não é iterada várias vezes, mas apenas executada uma vez sobre a coluna das datas.

### clean_na():

Esta função filtra dos dados vetorialmente da mesma forma que a função clean_types_numeric_variables. A única diferença é que a função inicial verifica se um valor é do tipo np.nan (valor faltante). Os passos dois e três são iterados 4 vezes, filtrando as variáveis numéricas da base de dados. Essa função é iterada apenas nas variáveis numéricas pois, além de os np.nan serem automáticamente removidos nas funções clean_type_ticker e clean_type_dates, iterar sobre variáveis não numéricas causa um erro no numpy.

### upper():

Esta função utiliza uma função do numpy para converter todas as letras dos tickers para maiúsculo.

### clean_repeat():

Esta função cria uma variável auxiliar, que será uma lista com índices identificando observações repetidas. Em seguida, aplica um loop aninhado para comparar cada linha com cada linha. Em cada comparação, ele testa tanto se o ticker quanto a data são iguais. Se forem, ele adiciona o índice da linha identificada como repetida na variável auxiliar. A lista conterá valores repetidos, mas isso não causará problema. Por fim, os dados são filtrados usando a função do numpy np.delete, recebendo como entrada a base de dados que será filtrada e a variável auxiliar (lista com os índices que precisam ser removidos). O parâmetro axis evita um bug do numpy.

## Módulo mvc_dal

### retrive():

Esta função implementa uma filtragem vetorizada por máscara booleana, da mesma forma que as funções anteriores. A diferença é que não é necessário definir uma função de teste inicial. Pode-se definir diretamente a máscara booleana a partir da comparação da linha dos tickers com o input ticker que a função recebe.

## Módulo mvc_model

### class ativo

Esta classe defini um objeto para o ativo selecionado, que receberá os seguintes atributos:

1. ticker: Código do ativo informado pelo usuário
2. ri: lista com as variações diárias do preço do ativo
3. rm: lista com as variações diárias do índice de mercado
4. rf: lista com as taxas livres de rísco
5. position: a posição onde estão os dados mais recentes
6. current_price: o preço mais recente do ativo

### estimation(): 

Esta função primeiro define o y e o x da regressão. O y é o prêmio de rísco do ativo. O x é o prêmio de rísco de mercado. Ambos precisam serem reconvertidos para numpy array para evitar bugs. Após essas definições, elas são utilizadas na função polyfit do numpy, que ajusta um polinômio a um conjunto de dados por MQO. Na função é requisitado que o polinômio seja de grau 1, ou seja, que se faça uma regressão linear simples. A função np.polyfit retorna, por padrão, primeiro o coeficiente angular e depois o linear. Nosso algoritmo optou por inverter essa ordem na linha return da função, mantendo a coerência com outras partes do desenvolvimento do software.

### alfa():

Este método tem como objetivo apenas simplificar a seleção do coeficiente alfa do modelo. Desse modo, o algoritmo apenas invoca o método estimation() e seleciona o valor alfa, ou seja, o primeiro valor da lista que estimation() retorna como saída. Esse valor alfa é a saída do método alfa().

### beta():

Este método, assim como o anterior, tem como objetivo apenas simplificar a seleção do coeficiente beta do modelo. Desse modo, o algoritmo apenas invoca o método estimation() e seleciona o valor beta, ou seja, o segundo valor da lista que estimation() retorna como saída. Esse valor beta é a saída do método beta().

### price():

calcula o preço teórico do ativo, a partir dos valores de alfa e beta obtidos na estimação. O algoritmo consiste em aplicar o seguinte cálculo:

P = Pi*(1 + rf + alfa + beta*(ri - rf))

onde:

P = Preço final estimado do ativo.
Pi = Preço atual do ativo (atributo do objeto ativo).
(rm - rf) = O prêmio de rísco de mercado.
rf = A rentabilidade atual do ativo livre de risco.

Importante lembrar que os valores precisam estar ajustados aos prazos que se está trabalhando. Por exemplo, se estamos considerando variação diária, mas temos apenas os dados de rentabilidade anual do ativo livre de risco, precisamos calcular o equivalente diário dessa taxa.

### risk_return():

Esta função recebe como entrada um valor alfa (NÃO é o mesmo alfa do método estimation() da classe ativo), que representa a parcela do capital que o usuário pretende investir em ativos livres de rísco, e retorna como saída uma lista contendo a rentabilidade esperada da carteira ótima de mercado e o rísco esperado da carteira ótima de mercado. Os valores serão computados segundo as fórmnulas abaixo (extraídas do artigo de Sharpe):

Rentabilidade esperada = alfa*(rentabilidade sem rísco) + (1 - alfa)*(rentabilidade de mercado)
Rísco esperado = (1 - alfa)*(Desvio padrão da rentabilidade de mercado)

