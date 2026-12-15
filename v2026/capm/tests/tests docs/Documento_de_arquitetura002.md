

# Versão 002 do documento de arquitetura

# Documento de arquitetura de software

## Estrutura geral

O software está organizado em duas partes principais, sendo a primeira um pipeline de dados (que visa executar o pré-processamento dos dados) e a segunda uma arquitetura Model-Viewer-Controller (MVC), com o objetivo executar o processamento científico e formatar a saída final dos dados e a utilização pelo usuário final.

## Pipeline

Composto dos seguintes módulos:

1. [pipeline_clean](Documento_de_funcoes.md)

## MVC

Composto dos seguintes módulos:

1. [mvc_dal](Documento_de_funcoes.md)
2. [mvc_model](Documento_de_funcoes.md)