# Lakehouse de combustíveis no Databricks

[![ci](https://github.com/edercarvalho/databricks-lakehouse-combustiveis/actions/workflows/ci.yml/badge.svg)](https://github.com/edercarvalho/databricks-lakehouse-combustiveis/actions/workflows/ci.yml)

Lakehouse no **Databricks Free Edition** com os preços de combustíveis publicados pela ANP.
Usa Unity Catalog, Auto Loader, Lakeflow Declarative Pipelines (antigo Delta Live Tables),
Delta Lake e Databricks Asset Bundles, com CI no GitHub Actions.

É o mesmo problema do projeto
[dbt-lakehouse-combustiveis](https://github.com/edercarvalho/dbt-lakehouse-combustiveis),
resolvido numa plataforma gerenciada ([ADR 0001](docs/decisions/0001-mesmos-dados-outra-plataforma.md)).

> **Status:** em construção, fase 1 de 6. A bronze já roda no Databricks Free Edition:
> 138 arquivos da ANP (2023–2026), 3,98 milhões de linhas, nenhuma em `_rescued_data`.

## Arquitetura

```mermaid
flowchart LR
    anp[Portal ANP<br/>CSVs mensais] -->|anp-landing<br/>fora do Databricks| vol
    subgraph uc[Unity Catalog: catálogo anp]
        vol[(Volume<br/>bronze.landing)] -->|Auto Loader| b[bronze.precos_revenda<br/>texto + linhagem]
        b -->|expectations do YAML| s[silver]
        s --> g[gold<br/>modelo dimensional]
    end
    yaml[conf/sources/*.yml<br/>contrato da fonte] -.-> b
    yaml -.-> s
```

- **Landing:** o `anp-landing` baixa os arquivos, confere o cabeçalho contra o contrato,
  converte para UTF-8, compacta e envia ao Volume com o hash do conteúdo no nome
  ([ADR 0002](docs/decisions/0002-ingestao-fora-do-databricks.md)).
- **Bronze:** uma streaming table por contrato, lida com Auto Loader. Tudo em texto, com
  evolução de schema, `_rescued_data` e colunas de linhagem
  ([ADR 0004](docs/decisions/0004-bronze-em-texto-com-auto-loader.md)).
- **Contrato YAML:** colunas, tipos, chaves, colunas sensíveis e regras de qualidade ficam em
  `conf/sources/`, fora do código ([ADR 0003](docs/decisions/0003-pipeline-guiado-por-contrato-yaml.md)).
- **Infraestrutura como código:** schemas, Volume e pipeline são declarados no bundle
  (`databricks.yml` e `resources/`), com ambientes `dev` (`anp_dev`) e `prod` (`anp`). O catálogo
  é criado uma vez por script, porque o Free Edition não aceita criá-lo pela API.

## Estrutura

```
conf/sources/          contratos das fontes (YAML)
resources/             recursos do bundle: Unity Catalog e pipeline
src/anp_landing/       ingestão: descoberta, download, preparo e envio ao Volume
src/lakehouse_anp/     código compartilhado: leitura do contrato e transformações puras
src/pipelines/         definições do pipeline declarativo
tests/                 pytest com Spark local
docs/                  decisões, limites do Free Edition e perguntas de entrevista
```

## Como rodar

Pré-requisitos: Python 3.12, [uv](https://docs.astral.sh/uv/), Java 17 (para o Spark
local) e a [CLI do Databricks](https://docs.databricks.com/aws/en/dev-tools/cli/install).

```bash
uv sync
uv run pytest                 # testes com Spark local, sem Databricks
uv run anp-landing --since 2023-01 --dry-run   # lista os arquivos publicados pela ANP
```

Com um workspace (Free Edition é gratuito):

```bash
databricks auth login --host https://<seu-workspace>.cloud.databricks.com
uv run python scripts/bootstrap_catalog.py anp_dev   # uma vez: cria o catálogo (ver docs/free-edition.md)
databricks bundle deploy -t dev                # cria schemas, Volume e pipeline
uv run anp-landing --since 2023-01 --volume /Volumes/anp_dev/bronze/landing
databricks bundle run -t dev lakehouse_anp     # executa o pipeline
```

## Limites do Free Edition

A computação é só serverless, com cota diária. O acesso à internet é restrito e é permitido
um pipeline ativo por tipo. O projeto foi desenhado em torno desses limites, e o que cada um
muda está em [docs/free-edition.md](docs/free-edition.md).

## Roteiro

- [x] **Fase 1:** landing no Volume, Unity Catalog pelo bundle, bronze com Auto Loader, contrato YAML
- [ ] **Fase 2:** silver com tipagem pelo contrato, expectations (warn/drop/fail) e AUTO CDC
- [ ] **Fase 3:** gold dimensional e métricas; liquid clustering, time travel, OPTIMIZE/VACUUM, UniForm
- [ ] **Fase 4:** testes de reconciliação (bronze x silver, nulos, duplicidade)
- [ ] **Fase 5:** job com agendamento e alerta; deploy dev/prod pelo GitHub Actions
- [ ] **Fase 6:** dashboard, diagrama final e comparação com o projeto dbt

## Documentação

- [Decisões de arquitetura](docs/decisions/)
- [Limites do Free Edition](docs/free-edition.md)
- [Perguntas de entrevista](docs/perguntas-de-entrevista.md)

## Licença

MIT. Os dados são da ANP, publicados como dados abertos.

---

Desenvolvido com assistência de IA (Claude). As decisões de arquitetura foram revisadas e
estão documentadas em [docs/decisions/](docs/decisions/).
