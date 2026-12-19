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

## Pontos que a documentação não cobre

Itens não citados na página de limites. Cada um é testado na primeira execução e o
resultado é registrado aqui.

| Item | Situação |
|---|---|
| Asset Bundles e CLI (`bundle validate/deploy`) | a testar |
| Token de acesso pessoal para o CI | a testar |
| Criação de catálogo pelo bundle (armazenamento padrão) | a testar |
| `root_path` do pipeline no `sys.path` (import do pacote `lakehouse_anp`) | a testar |
| Liquid clustering em streaming tables | a testar |
| UniForm (leitura como Iceberg) | a testar |
| Notificação por e-mail em falha de job | a testar |
