# 0003. Pipeline guiado por contrato em YAML

**Status:** aceita

## Contexto

Em pipelines Spark é comum nomes de coluna, tipos e regras ficarem espalhados pelo código.
Mudar a origem exige caçar strings em vários arquivos, e a regra de qualidade vive longe da
definição da coluna.

## Decisão

Cada fonte tem um arquivo em `conf/sources/<fonte>.yml` com:

- **landing:** caminho no Volume, formato e opções de leitura do Auto Loader;
- **columns:** nome na silver, nome na origem, tipo e função de limpeza;
- **chaves e ordenação:** chaves da silver e coluna de ordenação para o upsert;
- **sensitive_columns:** colunas da origem que não seguem para a silver, com o motivo;
- **quality:** regras de qualidade com ação `warn`, `drop` ou `fail`, aplicadas como
  expectations do pipeline.

O código lê os contratos com `lakehouse_anp.config`, que valida tudo antes de processar
qualquer dado. A validação cobre tipo suportado, função de limpeza conhecida, nomes em
snake_case, chaves existentes, ações válidas e coluna sensível que não esteja também mapeada.
O pipeline cria uma tabela bronze para cada contrato da pasta.

## Consequências

- Nova fonte com o mesmo formato = novo YAML, sem código novo.
- O contrato é usado em dois lugares: no `anp-landing`, que confere o cabeçalho antes do
  envio, e no pipeline. A mudança de layout é pega antes de chegar ao Databricks.
- As regras ficam revisáveis num diff de PR por quem não lê PySpark.
- Limite: transformações que não cabem num mapeamento coluna a coluna (agregações, SCD2,
  modelo dimensional) continuam em código. O YAML descreve a fonte, não o negócio.
