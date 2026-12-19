# 0001. Mesmos dados do projeto dbt, outra plataforma

**Status:** aceita

## Contexto

O projeto [dbt-lakehouse-combustiveis](https://github.com/edercarvalho/dbt-lakehouse-combustiveis)
já modela os preços de combustíveis da ANP com dbt e DuckDB. Este projeto precisa demonstrar
Databricks: Unity Catalog, Auto Loader, pipelines declarativos, Delta Lake e Asset Bundles.

## Decisão

Usar a mesma fonte (série histórica de preços da ANP) e o mesmo recorte de negócio.

## Consequências

- O domínio já é conhecido, inclusive os problemas reais da fonte (nomes de arquivo
  inconsistentes, linhas vazias, chaves com preços conflitantes). O esforço vai para a
  plataforma, não para entender dados novos.
- Os dois projetos podem ser comparados lado a lado: a mesma pergunta respondida com uma stack
  local e barata e com uma plataforma gerenciada. Os prós e contras ficam explícitos.
- O código de descoberta e download da ANP é reaproveitado (`src/anp_landing/catalog.py`,
  `download.py`).
- Custo: menos variedade de domínio no portfólio.
