# 0004. Bronze em texto, com Auto Loader e evolução de schema

**Status:** aceita

## Decisão

- **Leitura:** a bronze é uma streaming table do pipeline declarativo, alimentada pelo
  Auto Loader (`cloudFiles`) sobre o Volume de landing.
- **`cloudFiles.inferColumnTypes=false`:** todas as colunas chegam como texto. O formato
  brasileiro (`7,49`, `01/06/2024`) quebraria a inferência de tipos, e uma inferência errada
  na bronze contamina tudo depois. A tipagem é responsabilidade da silver, guiada pelo contrato.
- **`schemaEvolutionMode=addNewColumns`:** coluna nova na origem entra na bronze
  automaticamente; o pipeline reinicia o fluxo com o schema novo. O `anp-landing` já avisa
  da coluna nova no envio.
- **`rescuedDataColumn=_rescued_data`:** valores que não cabem no schema vão para uma coluna
  própria, em vez de serem descartados. A expectation `linha_sem_dado_resgatado` (warn)
  conta essas linhas.
- **Checkpoint e schema inferido:** ficam a cargo do pipeline declarativo. Não há
  `checkpointLocation` nem `schemaLocation` manuais, o que elimina uma fonte comum de erro
  (dois fluxos com o mesmo checkpoint).
- **Cabeçalhos:** são normalizados para snake_case (`Valor de Venda` vira `valor_de_venda`),
  porque o Delta não aceita espaços em nomes de coluna sem column mapping.
- **Linhagem:** colunas técnicas com prefixo `_`, extraídas de `_metadata`: arquivo de origem,
  data de modificação, dataset, período e momento da ingestão.
- **Organização:** liquid clustering por `_dataset` e `_period`, as colunas usadas para
  reprocessar ou auditar um mês.

## Consequências

- A bronze é um espelho fiel e auditável da origem. Toda linha aponta para o arquivo e a
  versão de onde veio.
- As transformações (`lakehouse_anp.bronze`) são funções puras sobre DataFrame, testadas com
  Spark local fora do Databricks.
