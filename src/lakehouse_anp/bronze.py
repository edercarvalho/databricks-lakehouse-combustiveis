"""Transformações da camada bronze, separadas do pipeline para poderem ser testadas com Spark local.

Regras da bronze:
- valores preservados como texto (a conversão de tipo é da silver, guiada pelo contrato);
- cabeçalhos normalizados para snake_case, porque o Delta não aceita espaços em nomes de coluna;
- colunas técnicas de linhagem, prefixadas com "_", que nunca são renomeadas.
"""

from __future__ import annotations

from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F

from .naming import snake_case

RESCUED_COLUMN = "_rescued_data"

# Caminho na landing: .../<fonte>/<dataset>/<periodo>__<hash>.csv.gz
_DATASET_FROM_PATH = r"/([^/]+)/[^/]+$"
_PERIOD_FROM_PATH = r"/(\d{4}-\d{2})__[^/]+$"


def _file_path() -> Column:
    return F.col("_metadata.file_path")


def with_lineage(df: DataFrame) -> DataFrame:
    """Adiciona arquivo de origem, dataset, período e momento da ingestão.

    Precisa ser aplicada direto sobre a leitura de arquivos, enquanto a coluna oculta
    _metadata ainda está disponível.
    """
    return df.withColumns(
        {
            "_source_file": _file_path(),
            "_source_modified_at": F.col("_metadata.file_modification_time"),
            "_dataset": F.regexp_extract(_file_path(), _DATASET_FROM_PATH, 1),
            "_period": F.regexp_extract(_file_path(), _PERIOD_FROM_PATH, 1),
            "_ingested_at": F.current_timestamp(),
        }
    )


def normalize_columns(df: DataFrame) -> DataFrame:
    """Renomeia os cabeçalhos da origem para snake_case, preservando as colunas técnicas."""
    renames = {c: snake_case(c) for c in df.columns if not c.startswith("_")}
    targets = list(renames.values()) + [c for c in df.columns if c.startswith("_")]
    if len(set(targets)) != len(targets):
        dup = sorted({t for t in targets if targets.count(t) > 1})
        raise ValueError(f"cabeçalhos distintos viram o mesmo nome em snake_case: {dup}")
    if any(not t for t in renames.values()):
        raise ValueError(f"cabeçalho sem caracteres válidos: {[c for c, t in renames.items() if not t]}")
    return df.withColumnsRenamed({c: t for c, t in renames.items() if c != t})


def to_bronze(df: DataFrame) -> DataFrame:
    return normalize_columns(with_lineage(df))
