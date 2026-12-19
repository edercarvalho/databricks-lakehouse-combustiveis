# Databricks Free Edition: limites e como o projeto lida com eles

Fonte: [Free Edition limitations](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations)
(consultada em dezembro de 2026). Os limites mudam; confira a página antes de reproduzir.

| Limite documentado | Efeito no projeto |
|---|---|
| Só computação serverless, com cota diária. Ao estourar, a computação fica indisponível pelo resto do dia | Recorte de dados a partir de 2023. Testes de transformação rodam com Spark local, no CI, sem gastar cota. O pipeline não roda a cada PR |
| Internet de saída restrita a domínios confiáveis | A ingestão roda fora do Databricks e envia os arquivos ao Volume pela Files API ([ADR 0002](decisions/0002-ingestao-fora-do-databricks.md)) |
| Um pipeline declarativo ativo por tipo | Bronze, silver e gold num pipeline só |
| Máximo de 5 tarefas de job simultâneas por conta | Job sequencial |
| Streaming serverless sem gatilho contínuo (só `AvailableNow`) | Auto Loader em modo incremental agendado, que é o caso de uso real (arquivos mensais) |
| Um SQL warehouse, tamanho 2X-Small | Suficiente para o dashboard |
| Sem uso comercial; contas inativas podem ser removidas | Projeto de estudo. O README guarda capturas de tela para continuar demonstrável |

## Primeira execução (dezembro de 2026)

- 138 arquivos (3 datasets × 46 meses, 2023-01 a 2026-11; a ANP não publicou 2026-04) enviados
  ao Volume: 569 MB de CSV viraram 91 MB compactados.
- Bronze: 3.982.193 linhas, 0 em `_rescued_data`. A contagem bate com os CSVs; 2.713 delas são
  linhas só com separadores (`;;;;`) presentes na origem, que a silver descarta.
- Atualização do pipeline: cerca de 1 min para alocar a computação serverless e 20 s de
  processamento.

## Armadilha no Windows (Git Bash)

O Git Bash converte argumentos que começam com `/` em caminhos do Windows: `/Volumes/...`
vira `C:/Program Files/Git/Volumes/...`, e `databricks api post /api/...` responde
`Not Found`. Use `MSYS_NO_PATHCONV=1` ou o PowerShell. O `anp-landing` recusa um `--volume`
que não comece com `/Volumes/`.

## Pontos que a documentação não cobre

Itens não citados na página de limites. Cada um é testado na primeira execução e o
resultado é registrado aqui.

| Item | Situação |
|---|---|
| Asset Bundles e CLI (`bundle validate/deploy`) | funciona, com login OAuth pela CLI (`databricks auth login`) |
| Token de acesso pessoal para o CI | a testar |
| Criação de catálogo pelo bundle | **não funciona**: a API exige storage root (`Metastore storage root URL does not exist`). `CREATE CATALOG` por SQL usa o armazenamento padrão e funciona, por isso existe `scripts/bootstrap_catalog.py` |
| `root_path` do pipeline no `sys.path` (import do pacote `lakehouse_anp`) | funciona |
| Liquid clustering em streaming tables | funciona (`cluster_by` no `@dp.table`) |
| UniForm (leitura como Iceberg) | a testar |
| Notificação por e-mail em falha de job | a testar |
