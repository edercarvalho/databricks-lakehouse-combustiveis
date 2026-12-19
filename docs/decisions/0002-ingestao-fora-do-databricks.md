# 0002. Download da ANP fora do Databricks, com envio para um Volume

**Status:** aceita

## Contexto

No Free Edition, a computação serverless só acessa a internet em "um conjunto limitado de
domínios confiáveis", sem lista publicada. O portal gov.br provavelmente não está nele.
Além disso, o portal recusa clientes sem User-Agent de navegador e muda o padrão dos nomes
de arquivo com frequência.

## Decisão

- O comando `anp-landing` roda fora do Databricks (máquina local ou GitHub Actions). Ele
  descobre os arquivos pela página da ANP, baixa para um cache local, converte para UTF-8,
  compacta com gzip e envia ao Volume `landing` pela Files API do Unity Catalog.
- Dentro do Databricks, o Auto Loader lê o Volume. A fronteira entre os dois mundos é um
  diretório de arquivos imutáveis.
- O nome de cada arquivo leva um hash do conteúdo (`2024-06__ab12cd34ef56.csv.gz`):
  - reenvio idêntico: o arquivo já existe e é pulado (idempotente);
  - revisão publicada pela ANP: vira arquivo novo, que o Auto Loader processa.
    Sobrescrever não funcionaria, porque o Auto Loader ignora caminhos já vistos;
  - a silver resolve a duplicidade entre versões pela chave da coleta.

## Alternativas descartadas

- **Download dentro de um notebook:** depende da lista de domínios liberados no Free Edition,
  que não é pública. Num workspace pago funcionaria, e a troca seria só de onde roda o
  `anp-landing`.
- **Sobrescrever com `cloudFiles.allowOverwrites`:** reprocessa o arquivo inteiro sem deixar
  rastro de qual versão gerou cada linha.

## Consequências

- O Volume guarda o histórico de versões publicadas, útil para auditoria.
- A compactação reduz o envio de 569 MB para 91 MB (2023–2026).
- É preciso credencial do workspace onde o `anp-landing` roda (perfil da CLI ou segredo no CI).
