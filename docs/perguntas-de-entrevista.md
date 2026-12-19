# Perguntas de entrevista sobre este projeto

Perguntas que um entrevistador pode fazer sobre cada fase, com a resposta curta que o
projeto sustenta. Servem de roteiro de estudo: se alguma resposta não estiver clara, o
código ou o ADR indicado explica.

## Fase 1: landing, Unity Catalog e bronze com Auto Loader

**Por que o download não roda dentro do Databricks?**
No Free Edition a computação serverless só acessa domínios liberados, sem lista pública.
A ingestão roda fora e envia ao Volume pela Files API. Num workspace pago daria para usar
um notebook ou job; a fronteira continua sendo um diretório de arquivos imutáveis
([ADR 0002](decisions/0002-ingestao-fora-do-databricks.md)).

**O que é um Volume e por que não DBFS?**
Volume é o objeto do Unity Catalog para arquivos não tabulares, com permissão e linhagem
como uma tabela. DBFS é legado e fica fora da governança do Unity Catalog. A recomendação
atual da Databricks é Volume.

**O que o Auto Loader faz que um `spark.read` não faz?**
Ele lembra quais arquivos já processou (estado no checkpoint) e lê só os novos. Também
infere e evolui o schema e guarda o que não couber em `_rescued_data`. Um `spark.read` relê
tudo a cada execução ou exige controle manual de quais arquivos são novos.

**Se a ANP corrigir um arquivo já publicado, o que acontece?**
O hash do conteúdo muda, então o `anp-landing` envia um arquivo novo
(`2024-06__<hash novo>.csv.gz`) sem sobrescrever o anterior. O Auto Loader processa o
arquivo novo e a silver resolve a duplicidade pela chave da coleta. Sobrescrever não
funcionaria: o Auto Loader ignora caminhos já vistos, a menos que `allowOverwrites` esteja
ligado.

**Por que a bronze guarda tudo como texto?**
O formato brasileiro (`7,49`, `01/06/2024`) quebraria a inferência de tipos. Erro de tipo na
bronze não tem volta sem reprocessar. A tipagem fica na silver, onde é explícita e testada
([ADR 0004](decisions/0004-bronze-em-texto-com-auto-loader.md)).

**O que acontece se a ANP adicionar uma coluna?**
O `anp-landing` registra um aviso. O Auto Loader, com `addNewColumns`, para o fluxo uma vez,
atualiza o schema e o pipeline reinicia com a coluna nova na bronze. A silver só usa as
colunas do contrato, então não quebra. Se faltar uma coluna do contrato, o `anp-landing`
falha antes do envio.

**Onde ficam o checkpoint e o schema do Auto Loader?**
Num pipeline declarativo, o próprio pipeline gerencia os dois. Fora dele seria preciso
definir `checkpointLocation` e `cloudFiles.schemaLocation`, e garantir que dois fluxos nunca
compartilhem o mesmo checkpoint.

**Para que serve o YAML de contrato?**
Tira do código nomes, tipos, chaves e regras. O mesmo contrato é usado na conferência do
cabeçalho antes do envio e no pipeline. Uma fonte nova com o mesmo formato vira um YAML
novo, sem código novo
([ADR 0003](decisions/0003-pipeline-guiado-por-contrato-yaml.md)).

**Por que liquid clustering e não partição por mês?**
Partição exige escolher a granularidade certa no começo; partições pequenas demais geram
muitos arquivos pequenos. O liquid clustering organiza os dados pelas colunas escolhidas e
pode ser redefinido sem reescrever a tabela. Para tabelas novas, a Databricks recomenda
liquid clustering em vez de partição e Z-ORDER.

**Como você testa código Spark sem gastar cota do Databricks?**
As transformações ficam em funções puras sobre DataFrame (`lakehouse_anp`), separadas do
código do pipeline. O pytest roda com Spark local no GitHub Actions. O pipeline em si só
amarra as funções aos decorators.

**Por que o catálogo não está no bundle, se os schemas estão?**
No Free Edition a API de catálogos exige um storage root, e a conta só tem o armazenamento
padrão, que é aceito apenas por SQL (`CREATE CATALOG`). O catálogo é criado uma vez por
script. Num workspace pago, com storage root ou external location, ele voltaria para o
bundle como `resources.catalogs`.

**Por que a bronze tem mais linhas do que os CSVs têm registros?**
Os arquivos da ANP têm linhas só com separadores (`;;;;`). A bronze é um espelho da origem e
as guarda; a silver as descarta. Saber explicar a diferença exata (2.713 linhas) é o que
transforma uma contagem em um teste de reconciliação.
