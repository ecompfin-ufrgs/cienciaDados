# novas tarefas

1. importar dados do yahoo finance, verificar API (inicialmente, salvar os dados com CSV, positeriormente, salvar com SQL para ganho de desempenho)

2. calcular todos os dados necessários (rentabilidade do ativo deve ser ln(p1/p0))

3. formula do preço
  3.1 Preço atual é o preço de fechamento do último pregão
  3.2 formula do preço deve ser corrigida pela rentabilidade logaritmica
  3.3 o Rm e o Rf que serão utilizados na precificação devem ser estimados por arima, ou seja, são as previsões de rentabilidade

4. Criar uma UI final usando Streamlit
  4.1 nelson recomenda adicionar, na saída final, a rentabilidade esperada para o ativo



