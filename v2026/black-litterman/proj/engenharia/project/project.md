# Projeto de software

Este documento descreve a arquitetura do projeto Black-Litterman. Ele parte dos [requisitos](../eng_requisitos/documentacao.md) e das [decisões da análise](../eng_requisitos/analise.md). Os identificadores `A-xx` e `FR-xx` apontam para esses documentos.

## 1. Visão geral

A arquitetura separa o que coleta dados do que atende o usuário:

- **Máquina local:** coleta dados, calcula os insumos do modelo e gera um snapshot.
- **Servidor:** o backend no PythonAnywhere lê o snapshot e calcula as carteiras. Ele não consulta fontes externas durante uma requisição.
- **Frontend:** consome a API do backend e pode ser trocado sem alterar o restante.

```text
        MÁQUINA LOCAL                              SERVIDOR E FRONTEND

  yfinance        BCB                                   Frontend
     |             |                                       | HTTP / JSON
     v             v                                       v
 +-------------------+                              +-------------+
 | bl/data           |  coleta e origem             | bl/api      |  rotas HTTP
 +-------------------+                              +-------------+
          |                                                |
          v                                                v
 +-------------------+                              +-------------+
 | bl/core           |  retornos e Σ                | bl/services |  carteira
 +-------------------+                              +-------------+
          |                                                |
          v                                                v
 +-------------------+                              +-------------+
 | bl/study          |  snapshot                    | bl/domain   |
 +-------------------+                              +-------------+
          |
          v
   snapshot.json ---------------- envio --------->  (lido pelo bl/services)
```

O `bl/domain` e o `bl/services` são usados tanto pelo servidor quanto pelos comandos locais (`python -m bl`).

## 2. Estrutura do repositório

Estão implementados `data`, `core`, `domain`, `services`, o snapshot do `study` e os comandos locais do `__main__.py`. Com eles, uma carteira é montada localmente do início ao fim. As demais pastas estão planejadas.

```text
v2026/black-litterman/
├── bl/
│   ├── __main__.py         comandos locais: snapshot e carteira
│   ├── core.py             simple_returns, excess_returns, covariance
│   ├── domain/             objetos reais e funções do Black-Litterman
│   │   ├── errors.py       DomainError e um erro por objeto
│   │   ├── asset.py        AssetClass, PriceSeries, Asset
│   │   ├── market.py       Market
│   │   ├── parameters.py   ModelParameters
│   │   ├── portfolio.py    Strategy, Portfolio
│   │   ├── views.py        View, AbsoluteView, RelativeView, view_from_dict
│   │   └── model.py        prior, posterior, optimize, pick_matrix, omega
│   ├── data/               coleta de dados
│   │   ├── yahoo.py        fetch_prices, fetch_benchmark, fetch_market_caps
│   │   ├── bcb.py          fetch_cdi
│   │   ├── storage.py      save, load, exists
│   │   ├── provenance.py   Provenance
│   │   ├── errors.py       SourceError, DataUnavailableError
│   │   ├── builders.py     caps_snapshot, build_asset, build_market
│   │   └── pipeline.py     SOURCES, run_dataset, run_all
│   ├── study/              rotinas locais do estudo
│   │   └── snapshot.py     build_snapshot, save_snapshot, make_snapshot
│   │                       (planejado: seleção por liquidez e market cap histórico)
│   ├── services/           casos de uso da carteira (local e servidor)
│   │   └── portfolio_builder.py  load_snapshot, build_portfolio, market_portfolio,
│   │                             save_portfolio, load_portfolio
│   ├── backtest/           planejado: walk-forward e métricas
│   └── api/                rotas HTTP (Flask)
│       └── app.py          create_app: /, /api/health, /api/assets, /api/portfolio
├── frontend/
│   └── index.html          página (HTML, CSS e JavaScript) servida pelo Flask em GET /
├── dados/                  dados locais, snapshot e carteiras, fora do Git
├── tests/                  notebooks de desenvolvimento (data, domain, study, services, api, frontend)
│                           e testes pytest (test_core, test_domain, test_data, test_services, test_api)
└── proj/                   documentos de engenharia e gestão
```

A pasta `dados/` está no `.gitignore` (A-16).

Toda função é escrita e testada primeiro num notebook de `tests/`. A função em teste fica definida nas células; as dependências já prontas no `bl` são importadas. Depois de testada, ela vai para o módulo, e os testes vão para os arquivos `test_*.py`.

Os testes `pytest` rodam da pasta `black-litterman` com `python -m pytest tests`. Eles não acessam a rede: as fontes do Yahoo e do BCB são trocadas por funções falsas (tests.md).

## 3. Camadas e dependências

| Camada | Onde roda | Responsabilidade | Pode importar |
|---|---|---|---|
| `domain` | Local e servidor | Objetos reais e funções do Black-Litterman | `bizdays`, `pandas`, `numpy`, `scipy` |
| `core` | Local | Cálculos estatísticos, sem rede ou arquivos | `pandas`, `numpy` |
| `data` | Local | Coleta, gravação local e montagem dos objetos | `domain`, `core` |
| `study` | Local | Geração do snapshot; seleção e market cap histórico planejados | `domain`, `core`, `data` |
| `backtest` | Local | Planejado | `domain`, `core`, `data` |
| `services` | Local e servidor | Casos de uso da carteira, a partir do snapshot | `domain` |
| `api` | Servidor | Rotas HTTP em Flask sobre o `services` | `domain`, `services` |
| `__main__` | Local | Comandos `snapshot` e `carteira` | `data`, `study`, `services`, `domain` |
| `frontend` | Navegador (o arquivo é entregue pelo Flask) | Interface: ativos, views, carteira | Somente a API, por HTTP |

Regras principais:

1. `domain` e `core` não fazem I/O e não importam `data`.
2. `data` importa `domain` para montar os objetos; o contrário não acontece.
3. `services` e `api` não importam `data`. O servidor só lê o snapshot.
4. O frontend não importa `bl` (A-11).

Erros de valor inválido usam `ValueError`, do próprio Python. No domínio, cada objeto tem seu erro (`InvalidAssetError`, `InvalidPortfolioError` etc.), todos derivados de `DomainError`, que herda de `ValueError` (`domain/errors.py`). Na coleta, uma fonte que falha levanta `SourceError`, e a falta de todas as fontes levanta `DataUnavailableError` (`data/errors.py`). Na API, todos viram respostas no formato `{"error": {"code", "message"}}` (§5.6).

### 3.1 Paradigmas

| Camada | Paradigma | Motivo |
|---|---|---|
| `domain` (objetos) | Orientado a objetos | Reúne dados e regras dos objetos reais (A-19, A-20) |
| `domain` (modelo) | Funções | O Black-Litterman não tem estado nem identidade (A-20) |
| `core`, `data`, `study`, `services` | Modular | Transformações, coletas e casos de uso simples |

## 4. Modelo de domínio

Todos os objetos são `@dataclass(frozen=True)`: imutáveis e validados ao serem criados.

```text
Market ──contém──▶ bizdays.Calendar
   └── universe ──contém──▶ Asset ──contém──▶ PriceSeries
                                └── usa ──▶ AssetClass

Portfolio ──refere-se pelo ticker──▶ Asset
Portfolio ──usa──▶ Strategy, ModelParameters
View      ──refere-se pelo ticker──▶ Asset
```

### 4.1 Objetos

| Objeto | Tipo | Atributos | Métodos |
|---|---|---|---|
| `AssetClass` | Enum | `STOCK`, `ETF`, `BOND`, `CURRENCY`, `CRYPTO` | — |
| `PriceSeries` | Objeto de valor | `series: pd.Series`, `currency: str`, `adjusted: bool` | `price_at`, `slice` |
| `Asset` | Identificado pelo ticker | `ticker`, `asset_class`, `market`, `prices`, `returns`, `excess_returns`, `market_cap`, `issuer` | `price_at`, `market_cap_at`, `mean_excess_return` |
| `Market` | Objeto | `code`, `location`, `currency`, `timezone`, `trading_hours`, `calendar`, `universe`, `risk_free`, `benchmark` | `find_asset`, `list_assets`, `market_portfolio` |
| `Strategy` | Enum | `MARKET`, `BLACK_LITTERMAN`, `EQUAL_WEIGHT` | — |
| `Portfolio` | Entidade, identificada pelo `id` | `id`, `name`, `weights`, `reference_date`, `strategy`, `parameters`, `views` | `validate`, `expected_return`, `volatility`, `compare`, `to_dict`, `from_dict` |
| `View` | Classe abstrata | `expected_return` (decimal ao ano, acima do CDI) | `pick_row`, `validate`, `to_dict` |
| `AbsoluteView` | Subclasse de `View` | `asset` | — |
| `RelativeView` | Subclasse de `View` | `long_asset`, `short_asset` | — |
| `ModelParameters` | Objeto de valor | `tau = 0.05`, `delta = 2.5`, `max_weight = 0.50` | `validate` |

Escolhas de estrutura:

- **`Asset`:** igualdade e hash usam só o ticker. Por isso ele pode ser chave de dicionário. O ISIN fica fora da primeira versão.
- **Séries no `Asset`:** o `Asset` guarda preço, retorno simples, excesso de retorno e market cap, todos como séries mensais. Os retornos são calculados no `builders`. O market cap é uma série com datas, para receber depois o histórico da CVM. Por isso o `Market` não tem mais `market_caps`.
- **`Market.universe`:** é um mapa ticker → `Asset`, para busca direta e sem repetição.
- **`Market.calendar`:** é o calendário B3 da `bizdays`, usado diretamente (A-21).
- **`Portfolio`:** é a única entidade. Duas carteiras com os mesmos pesos continuam sendo carteiras diferentes. `to_dict` e `from_dict` só convertem; quem grava em arquivo é o `services`, porque o `domain` não faz I/O. A carteira BL guarda as views com que foi montada (`views`), para se saber depois de onde vieram os pesos; a de mercado não tem views. As views precisam citar ativos da carteira. Carteiras gravadas antes desse campo abrem sem views.
- **Ticker:** 4 caracteres, o primeiro uma letra, seguidos de 1 ou 2 dígitos (PETR4, TAEE11, B3SA3).

### 4.2 Funções do modelo

O Black-Litterman é um processo sem estado que usa os objetos (A-20).

| Função | Entrada | Saída |
|---|---|---|
| `prior(market_caps, sigma, params)` | Market caps por ticker, Σ e `ModelParameters` | Π |
| `posterior(pi, views, sigma, params)` | Π, lista de `View`, Σ e `ModelParameters` | `μ_BL` |
| `optimize(mu, sigma, params, reference_date, name, views=())` | `μ_BL`, Σ, `ModelParameters` e as views usadas | `Portfolio`, com as views registradas |
| `pick_matrix(views, assets)` | Views e ordem dos ativos | P e Q |
| `omega(P, sigma, tau)` | P, Σ e τ | Ω, por He-Litterman |

Tipos usados nas funções (A-23):

| Dado | Tipo | Forma |
|---|---|---|
| Σ | `pd.DataFrame` | n × n, índice e colunas = tickers |
| Π, `μ_BL` | `pd.Series` | n valores, índice = tickers |
| Market caps | `pd.Series` | índice = tickers; pode ter ativos a mais |
| P | `np.ndarray` | k × n |
| Q | `np.ndarray` | k |
| Ω | `np.ndarray` | k × k, diagonal |

As entradas e saídas têm rótulos. Dentro das funções, a conta é feita em `numpy`, na ordem de `sigma.index`.

O `prior` recebe os market caps, não o `Market`, porque o servidor só tem o snapshot. Ele usa os ativos de Σ e renormaliza os market caps para somar 1 (A-06). Como só a proporção importa, servem também os pesos da carteira de mercado. O `Market` continua na rotina local e no backtest, onde dá os pesos de mercado de cada data.

Uso esperado:

```python
params = ModelParameters(tau=0.05, delta=2.5, max_weight=0.50)
pi = prior(snapshot["market_caps"], sigma, params)                # servidor
# pi = prior(market.market_portfolio(data).weights, sigma, params)  # rotina local e backtest
mu = posterior(pi, views, sigma, params)
portfolio = optimize(mu, sigma, params, reference_date=date(2026, 11, 17), name="BL top 10", views=views)
```

## 5. Coleta e cálculos

### 5.1 Fontes da fase inicial

Cada fonte é uma função que devolve o dado no formato do projeto e um `Provenance` (A-22).

Os dados são **mensais**. Cada mês é rotulado no último dia do calendário, e o mês em curso, incompleto, fica de fora.

| Função | Fonte | Saída |
|---|---|---|
| `yahoo.fetch_prices(tickers, start, end)` | yfinance | `pd.DataFrame`: meses × tickers, fechamento ajustado |
| `yahoo.fetch_benchmark(start, end)` | yfinance | `pd.Series`: Ibovespa por mês |
| `yahoo.fetch_market_caps(tickers, as_of)` | yfinance | `pd.Series`: market cap por ticker no último dia do último mês completo até `as_of` |
| `bcb.fetch_cdi(start, end)` | BCB, SGS 4391 | `pd.Series`: CDI em decimal ao mês |

- **`Provenance`:** guarda `source`, `collected_at` (em UTC), `period_start` e `period_end`.
- **`storage`:** grava cada dado em `dados/<nome>.parquet`, com a origem ao lado em `.json`.
- **`pipeline`:** busca o dado, valida e grava. O dicionário `SOURCES` lista as fontes de cada conjunto, em ordem. Se uma fonte falha, o pipeline tenta a próxima. Hoje cada conjunto tem uma fonte só. Se todas as fontes do CDI falharem, o pipeline usa o último CDI gravado e avisa no log (`USE_LAST_SAVED`), porque a API do BCB cai com frequência. Os outros conjuntos continuam dando erro.
- **`builders`:** monta os `Asset` e o `Market`, cortando todas as séries na data de referência. O `caps_snapshot` põe o market cap do Yahoo no formato datas × tickers, datado do fim do mês.

**Market cap do fim do mês:** é a quantidade de ações (`fast_info["shares"]`) vezes o fechamento do último pregão do mês, sem ajuste por proventos. É a mesma conta do `marketCap` do Yahoo, com o preço do fim do mês no lugar do último preço. O fechamento e a quantidade de ações ficam na mesma base de desdobramentos (FR-BKT-06). A quantidade de ações é a atual; para datas antigas, o histórico virá da CVM.

O Yahoo usa a quantidade de ações da empresa inteira em cada classe (PETR3 e PETR4). Duas classes da mesma empresa na carteira contariam a empresa em dobro.

COTAHIST, CVM e brapi ficam para as próximas fases.

### 5.2 Cálculos

| Função | Entrada | Saída |
|---|---|---|
| `simple_returns(prices)` | Preços, datas × tickers | Retornos simples |
| `excess_returns(returns, risk_free)` | Retornos e CDI | Retornos acima do CDI |
| `covariance(returns, periods_per_year=12)` | Retornos | Σ anualizada, só com as datas em que todos os ativos têm retorno; simétrica e PSD, com o número de condição no log (RF-TRA-06) |

Fluxo: `pipeline` → `build_market` (`simple_returns`, `excess_returns`) → `covariance` → `prior`.

### 5.3 Snapshot

O snapshot é o único insumo de mercado do servidor (A-14). Ele é gerado pela rotina local (`study/snapshot.py`) e gravado em `dados/snapshot.json`.

| Campo | Conteúdo |
|---|---|
| `generated_at` | Quando a rotina rodou (UTC) |
| `data_as_of` | Último mês completo nos dados |
| `tickers` | Ativos, na ordem das matrizes |
| `sigma` | Σ anualizada, com dados mensais de jan/2012 até o último mês completo |
| `market_caps` | Market cap de cada ativo no último dia do mês de `data_as_of` |
| `delta` | δ usado |
| `provenance` | Fonte e data de coleta de cada dado |

| Função | Onde | O que faz |
|---|---|---|
| `make_snapshot(tickers, start, end, delta)` | `study` | `run_dataset` → `excess_returns` → `covariance` → `build_snapshot`. Para se o market cap e os retornos não terminarem no mesmo mês |
| `build_snapshot(...)` | `study` | Monta o dicionário e confere Σ, market caps e δ |
| `save_snapshot(snapshot, path)` | `study` | Grava num arquivo temporário e só depois troca pelo definitivo: se falhar, o snapshot anterior continua valendo (FR-COL-08) |
| `load_snapshot(path)` | `services` | Lê o snapshot; a origem volta como dicionário, porque o servidor não importa `data` |

Quando o usuário escolhe ativos, o `services` recorta Σ, e o `prior` renormaliza os market caps desses ativos para formar `w_mkt`.

### 5.4 Carteira

| Função | O que faz |
|---|---|
| `expected_returns(snapshot, tickers, views, params)` | Π (equilíbrio) e μ (posterior) dos ativos escolhidos, em % a.a. acima do CDI |
| `build_portfolio(snapshot, tickers, views, params, name)` | Confere os ativos, recorta Σ e roda `prior → posterior → optimize` (T-14) |
| `market_portfolio(snapshot, tickers)` | Carteira de mercado dos mesmos ativos, para comparar |
| `save_portfolio(portfolio, directory)` | Grava o `Portfolio` em `dados/carteiras/<id>.json`, com as views |
| `load_portfolio(path)` | Lê uma carteira gravada |

Comandos locais:

```text
python -m bl snapshot --tickers PETR4 VALE3 ITUB4 BBDC4 WEGE3 ABEV3 B3SA3 BBAS3
python -m bl carteira --tickers PETR4 VALE3 ITUB4 WEGE3 --view "WEGE3=10" --view "ITUB4>BBDC4=3"
```

- **Views:** `ATIVO=q` (absoluta) e `A>B=q` (relativa), com q em % ao ano acima do CDI (A-08).
- **Opções da carteira:** `--max-weight` (em %, padrão 50), `--tau`, `--name`, `--snapshot` e `--dir`. O δ vem do snapshot, porque Π depende dele.
- **Saída:** as views gravadas na carteira (escritas por `format_view`, o inverso de `parse_view`), pesos da carteira e da de mercado, a diferença, Π e μ de cada ativo, e o retorno esperado (pelo μ) e a volatilidade das duas carteiras. Erros de uso aparecem como mensagem, sem traceback.

### 5.5 Construção da carteira, módulo a módulo

A carteira é construída em duas fases. A primeira junta os dados de mercado no snapshot; a segunda monta a carteira a partir dele.

```text
 FASE 1 — SNAPSHOT  (python -m bl snapshot --tickers ...)            só na máquina local
 ─────────────────────────────────────────────────────────────────────────────────────
 __main__._cmd_snapshot
        │
        ▼
 study/snapshot.make_snapshot
        │
        ├─► data/pipeline.run_dataset("prices") ──► data/yahoo.fetch_prices ──┐
        ├─► data/pipeline.run_dataset("cdi") ─────► data/bcb.fetch_cdi ───────┤ valida, grava em dados/
        └─► data/pipeline.run_dataset("market_caps") ► data/yahoo.fetch_market_caps ┘ (+ Provenance)
        │
        ├─► core.simple_returns ─► core.excess_returns ─► core.covariance  =  Σ
        │
        └─► study/snapshot.build_snapshot ─► save_snapshot  ──►  dados/snapshot.json
                                                                   (Σ, market caps, δ, data, origem)

 FASE 2 — CARTEIRA  (python -m bl carteira --tickers ... --view ...)      local ou servidor
 ─────────────────────────────────────────────────────────────────────────────────────
 __main__._cmd_carteira
        │   parse_view ─► domain/views (AbsoluteView, RelativeView)
        │   domain/parameters.ModelParameters (τ, δ do snapshot, peso máximo)
        ▼
 services/portfolio_builder
        │   load_snapshot ─► recorta Σ e market caps para os ativos escolhidos
        │
        ├─► expected_returns
        │       domain/model.prior      Π = δ Σ w_mkt
        │       domain/model.posterior  P, Q (pick_matrix), Ω (omega)  ─►  μ_BL
        │
        ├─► build_portfolio
        │       domain/model.optimize   máx w'μ − δ/2 w'Σw  ─►  Portfolio (BL, com as views)
        │
        ├─► market_portfolio            w_mkt dos mesmos ativos ─►  Portfolio (mercado)
        │
        └─► save_portfolio  ──►  dados/carteiras/<id>.json
        ▼
 saída: pesos BL × mercado, Π, μ, retorno esperado e volatilidade
```

| # | Módulo e função | Entra | Sai |
|---|---|---|---|
| 1 | `data/yahoo.fetch_prices` | Tickers, início e fim | Preços de fim de mês (datas × tickers) |
| 2 | `data/bcb.fetch_cdi` | Início e fim | CDI do mês (decimal ao mês); se o BCB cair, o último gravado |
| 3 | `data/yahoo.fetch_market_caps` | Tickers e data | Market cap do último dia do mês (ações × fechamento) |
| 4 | `data/pipeline.run_dataset` | Nome do conjunto | Dado validado, gravado em `dados/`, com a origem (`Provenance`) |
| 5 | `core.simple_returns` e `excess_returns` | Preços e CDI | Retorno mensal acima do CDI |
| 6 | `core.covariance` | Excesso de retorno | Σ anual (×12), simétrica e PSD |
| 7 | `study/snapshot.build_snapshot` e `save_snapshot` | Σ, market caps, δ, data e origem | `dados/snapshot.json` |
| 8 | `services/portfolio_builder.load_snapshot` | `snapshot.json` | Σ (DataFrame), market caps (Series), δ e data |
| 9 | `__main__.parse_view` | `"WEGE3=10"`, `"ITUB4>BBDC4=3"` | `AbsoluteView` e `RelativeView` |
| 10 | `domain/model.prior` | Market caps e Σ recortada | Π = δΣw_mkt, com w_mkt renormalizado nos ativos escolhidos |
| 11 | `domain/model.posterior` | Π, views, Σ e τ | μ_BL = Π + τΣP'(PτΣP' + Ω)⁻¹(Q − PΠ), com Ω = diag(PτΣP') |
| 12 | `domain/model.optimize` | μ_BL, Σ, δ e peso máximo | `Portfolio` que maximiza w'μ − δ/2·w'Σw, com soma 1, w ≥ 0 e w ≤ peso máximo; guarda as views |
| 13 | `services/portfolio_builder.market_portfolio` | Market caps | `Portfolio` de mercado, para comparar |
| 14 | `services/portfolio_builder.save_portfolio` | `Portfolio` | `dados/carteiras/<id>.json` (pesos, parâmetros e views) |

Papel de cada camada no fluxo:

- **`data` e `core`:** só na máquina local; buscam os dados e calculam Σ.
- **`study`:** junta tudo num arquivo só, o snapshot.
- **`domain`:** a matemática do Black-Litterman e os objetos (views, parâmetros, `Portfolio`), sem I/O.
- **`services`:** liga o snapshot ao `domain`. É a camada que a API chama, no lugar do `__main__`.

### 5.6 API

A API (`bl/api/app.py`, Flask) é a porta do servidor: o frontend pede por HTTP e recebe JSON (A-11).
Ela só traduz JSON em objetos do domínio, chama o `services` e devolve o resultado; a conta é a mesma do comando `carteira`.

| Rota | O que faz |
|---|---|
| `GET /` | Entrega a página do frontend (`frontend/index.html`) |
| `GET /api/health` | Confere se o servidor está no ar |
| `GET /api/assets` | Catálogo: ativos do snapshot, data dos dados e origem de cada dado (FR-API-01) |
| `POST /api/portfolio` | Carteira BL dos ativos, views e parâmetros recebidos, com a de mercado para comparar (FR-API-02) |

Pedido da carteira (as views no formato do `View.to_dict`; `tau`, `max_weight` e `name` são opcionais):

```json
{"tickers": ["PETR4", "VALE3", "ITUB4", "WEGE3", "ABEV3"],
 "views": [{"type": "absolute", "asset": "WEGE3", "expected_return": 0.10},
           {"type": "relative", "long_asset": "ITUB4", "short_asset": "VALE3", "expected_return": 0.03}],
 "max_weight": 0.5, "tau": 0.05, "name": "Minha carteira"}
```

Resposta: `data_as_of`; `portfolio` (o `Portfolio.to_dict()`, com pesos, parâmetros usados e views);
`market_weights`; `expected_returns` (`pi` e `mu`); `metrics` (retorno esperado e volatilidade da BL e da de mercado).
δ vem do snapshot. A API não grava a carteira (§7).

Erros (FR-API-04): sempre `{"error": {"code", "message"}}`, com mensagem em português (RNF-09).

| Código | Status | Quando |
|---|---|---|
| `INVALID_REQUEST` | 400 | Corpo fora do formato, campo faltando, ticker fora do snapshot ou repetido |
| `INVALID_VIEW` | 400 | View incompleta, de tipo desconhecido, com ativo não escolhido, duplicada ou dependente |
| `INVALID_PARAMETERS` | 400 | `tau` ou `max_weight` não numérico ou fora das regras |
| `INFEASIBLE_OPTIMIZATION` | 400 | Poucos ativos para o peso máximo, ou otimização sem solução |
| `NOT_FOUND`, `METHOD_NOT_ALLOWED`, `UNSUPPORTED_MEDIA_TYPE` | 404, 405, 415 | Rota inexistente, método errado, corpo que não é JSON |
| `SNAPSHOT_UNAVAILABLE` | 503 | Servidor sem snapshot (T-15) |
| `INTERNAL_ERROR` | 500 | Qualquer outra falha; o traceback fica só no log |

- **`create_app(snapshot_path)`:** fábrica do app; os testes passam um snapshot fictício.
- **O snapshot é lido a cada requisição:** um snapshot novo vale sem reiniciar o servidor.
- **Tratadores de erro (`@app.errorhandler`):** as rotas não têm `try/except`. Os erros do domínio
  (`DomainError`, que é `ValueError`) viram 400, com o código escolhido pelo tipo do erro.
- **Rodar localmente:** `flask --app bl.api.app run` e abrir `http://127.0.0.1:5000/` (a página)
  ou `http://127.0.0.1:5000/api/assets` (o JSON).

### 5.7 Frontend

A página (`frontend/index.html`) é um arquivo só, com HTML, CSS e JavaScript, sem biblioteca.
O Flask apenas entrega o arquivo em `GET /`; a página roda no navegador e conversa com a API por `fetch`,
como faria um frontend hospedado em outro lugar (A-11). Ela não importa nada do `bl`.

1. **Ativos:** caixas de seleção a partir de `GET /api/assets`, todas marcadas no início; exige pelo menos 5 (A-10).
   Mostra a data dos dados e a origem de cada um.
2. **Views:** formulário de view absoluta ou relativa entre os ativos marcados; lista com botão de remover.
3. **Carteira:** nome, peso máximo e τ; `POST /api/portfolio` e tabela com pesos BL e de mercado, Π e μ,
   e as métricas. Uma mudança depois do cálculo marca o resultado como desatualizado.

Os erros da API aparecem com a mensagem dela; o servidor fora do ar aparece como falha de conexão.
A página confere antes de enviar só o que evita um pedido inútil (menos de 5 ativos, peso ou τ fora da faixa);
as regras do modelo continuam na API.

## 6. Planejado

As partes abaixo seguem as decisões da análise, mas ainda não têm assinaturas:

- **`study`:** seleção por liquidez com o COTAHIST, market cap histórico com a CVM e de-para de tickers.
- **`backtest`:** walk-forward sem views, custos de transação, benchmarks e métricas (A-03, A-13, A-17).
- **Publicação:** a API no PythonAnywhere e o envio do snapshot ao servidor.
- **`frontend`:** resultados do backtest do estudo na página (FR-UI-03) e acompanhamento (FR-UI-04).
- **Acompanhamento:** marcação a mercado de uma carteira pronta, com a brapi (A-18).
- **Tratamento de dados:** regra de dados faltantes (FR-TRA-02). O alinhamento já é feito pelo fim do mês, e um preço faltando vira retorno vazio, sem preenchimento.

## 7. Dados publicados e dados locais

| Conteúdo | Git | Servidor |
|---|---|---|
| Código e documentos | Sim | Sim |
| Snapshot | Não | Sim |
| Carteiras gravadas (`dados/carteiras/`) | Não | A definir; a API ainda não grava carteiras |
| Séries de preços do Yahoo | Não | Não |
| COTAHIST e dados da Bloomberg | Não | Não |
| Quantidade de ações da CVM | Pode entrar, com atribuição | Não |

## 8. Dependências

| Pacote | Uso |
|---|---|
| `pandas`, `numpy` | Dados e cálculos |
| `scipy` | Otimização |
| `bizdays` | Calendários B3 e ANBIMA |
| `yfinance` | Coleta de preços e market cap |
| `requests` | Coleta do CDI |
| `flask` | API (servidor) |
| `pyarrow` | Gravação em Parquet |

O servidor precisará só de `pandas`, `numpy`, `scipy` e `bizdays`.

## 9. Decisões de arquitetura

| Decisão | Motivo | Referência |
|---|---|---|
| API entre frontend e backend | Permite trocar o frontend | A-11 |
| Snapshot como única fonte do servidor | Elimina coleta ao vivo no servidor | A-14 |
| Objetos reais no domínio | Responde à estrutura de dados de cada conceito | A-20 |
| Black-Litterman em funções | Processo sem estado nem identidade | A-20 |
| `bizdays` usado diretamente | Evita uma classe que só repetiria a biblioteca | A-21 |
| Duas fontes na fase inicial | Mantém a coleta simples | A-22 |
| Rótulos nas entradas, `numpy` por dentro | Garante a ordem dos ativos | A-23 |
| Dados mensais | Frequência mais usada no Black-Litterman | Equipe, 2026-12-13 |
| `Asset` guarda as séries | Preço, retornos e market cap ficam junto do ativo | Equipe, 2026-12-13 |
| Σ na otimização | Preserva o teste sem views | A-07 |
| `prior` recebe market caps, não o `Market` | O servidor só tem o snapshot | Equipe, 2026-12-13 |
| Peso máximo padrão de 50% (antes 20%), ainda ajustável | 20% forçava carteiras quase iguais com poucos ativos | Equipe, 2026-12-13; muda RF-MOD-18, A-07 e A-10 |
| Σ de jan/2012 até o último mês completo | Usa os dados mais recentes | Equipe, 2026-12-13 |
| Market cap do último dia do mês dos dados | Retornos e market cap na mesma data | Equipe, 2026-12-13 |
| CDI usa o último dado gravado se o BCB falhar | A API do BCB cai com frequência | Equipe, 2026-12-13 |
| Carteira guardada como `Portfolio`, um JSON por id | Mantém a identidade da carteira | Equipe, 2026-12-13 |
| A carteira guarda as views com que foi montada | Sem as views, a carteira gravada não pode ser explicada nem reproduzida | Equipe, 2026-12-13 |
| `services` separado do `domain` | O `domain` não faz I/O; o `services` é chamado pelos comandos e pela API | §3 |
| API em Flask | Opção inicial do RNF-01; roda como app WSGI no PythonAnywhere | Equipe, 2026-12-13 |
| Frontend em HTML e JavaScript, servido pelo Flask | Roda no PythonAnywhere sem plano pago (o Streamlit não roda, A-11) e continua separado: só fala com a API | Equipe, 2026-12-13; muda a opção inicial do A-11 |
| A API lê o snapshot a cada requisição | O arquivo é pequeno, e um snapshot novo vale sem reiniciar | Equipe, 2026-12-13 |

## 10. Rastreabilidade

| Requisito | Onde |
|---|---|
| FR-COL-01, FR-COL-02 | `data/yahoo.py` (`fetch_prices`) |
| FR-COL-03 | `data/bcb.py` |
| FR-COL-04 | `data/yahoo.py` (`fetch_market_caps`) |
| FR-COL-05, FR-COL-06 | Planejado: `study` |
| FR-COL-07 | `study/snapshot.py` (`make_snapshot`), comando `python -m bl snapshot` |
| FR-COL-08 | `save_snapshot` (troca só no fim) e `pipeline` (último CDI gravado) |
| FR-TRA-01 | `yahoo`, `bcb` (rótulo no fim do mês) |
| FR-TRA-02 | Planejado |
| FR-TRA-03 | `core.simple_returns`, `builders.build_asset` |
| FR-TRA-04 | `core.excess_returns` |
| FR-TRA-05, RF-TRA-06 | `core.covariance` |
| FR-MOD-01 | `Market.market_portfolio` |
| FR-MOD-02 | `model.prior` |
| FR-MOD-03 | `ModelParameters.delta`; estimação planejada |
| FR-MOD-04, FR-MOD-05 | `domain/views.py` |
| FR-MOD-06 | `model.pick_matrix` |
| FR-MOD-07 | `model.omega` |
| FR-MOD-08, FR-MOD-09 | `model.posterior` |
| FR-MOD-10, FR-MOD-13 | `model.optimize` |
| FR-MOD-11 | `Portfolio.compare` |
| FR-MOD-12 | `Portfolio.expected_return`, `Portfolio.volatility` |
| Origem dos dados (NFR) | `data/provenance.py`, `data/storage.py`, `data/pipeline.py` |
| FR-API-01 | `api/app.py` (`GET /api/assets`) |
| FR-API-02 (T-14, T-16, T-17) | `api/app.py` (`POST /api/portfolio`) sobre `services/portfolio_builder.py` |
| FR-API-04 | `api/app.py` (`register_error_handlers`, `parse_portfolio_request`) |
| FR-COL-08 (T-15) | `api/app.py`: sem snapshot, 503 `SNAPSHOT_UNAVAILABLE` |
| FR-UI-01, FR-UI-02 | `frontend/index.html` (ativos e views); a seleção inicial dos 10 mais líquidos depende do `study` |
| FR-UI-03 | `frontend/index.html` (pesos e métricas); resultados do backtest planejados |
| FR-SEL, FR-BKT, FR-UI-04, FR-API-03 | Planejado |

## 11. Ordem de implementação

1. **Domínio:** implementar os objetos e as funções do modelo e testar com dados fictícios (T-01 a T-09). Concluída, exceto o T-01, que depende dos números de um exemplo publicado.
2. **Coleta e cálculos:** implementar `data` e `core` e testar sem rede (T-11, T-12). Concluída.
3. **Snapshot:** gerar o snapshot na máquina local. Concluída, com os comandos `python -m bl snapshot` e `python -m bl carteira`.
4. **Backend:** implementar `services` e `api` e publicar no PythonAnywhere. O `services` e a `api` estão feitos e testados (T-14 a T-17); falta a publicação.
5. **Estudo e backtest:** COTAHIST, CVM e motor do backtest.
6. **Frontend:** página servida pelo Flask, com ativos, views e carteira. Faltam os resultados do backtest.

## 12. Pontos em aberto

- Calendário B3 da `bizdays`: a versão instalada termina em 31/12/2025.
- Market cap com duas classes da mesma empresa (ex.: PETR3 e PETR4): manter só a mais líquida ou dividir pela quantidade de ações de cada classe.
- Uso da Bloomberg (A-16).
