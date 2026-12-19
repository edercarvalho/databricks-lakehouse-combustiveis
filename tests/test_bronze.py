import gzip
import os
import sys

import pytest

from lakehouse_anp.bronze import normalize_columns, to_bronze

HEADER = "Regiao - Sigla;Estado - Sigla;Município;Valor de Venda"


@pytest.fixture
def landing(tmp_path):
    """Volume de landing simulado: <raiz>/precos_revenda/<dataset>/<periodo>__<hash>.csv.gz"""
    folder = tmp_path / "precos_revenda" / "gasolina-etanol"
    folder.mkdir(parents=True)
    content = f"{HEADER}\nN;AC;RIO BRANCO;7,49\nN;AP;MACAPÁ;6,99\n"
    (folder / "2024-06__abcdef012345.csv.gz").write_bytes(gzip.compress(content.encode("utf-8")))
    return tmp_path / "precos_revenda"


def read(spark, path):
    return (
        spark.read.format("csv")
        .option("sep", ";")
        .option("header", "true")
        .option("encoding", "UTF-8")
        .option("recursiveFileLookup", "true")
        .load(str(path))
    )


# No Windows o Spark só lê arquivos locais com winutils/hadoop.dll (HADOOP_HOME). O CI roda em Linux.
needs_file_io = pytest.mark.skipif(
    sys.platform == "win32" and not os.environ.get("HADOOP_HOME"),
    reason="leitura de arquivos pelo Spark no Windows exige HADOOP_HOME com winutils",
)


@needs_file_io
def test_bronze_keeps_text_normalizes_headers_and_adds_lineage(spark, landing):
    df = to_bronze(read(spark, landing))
    assert df.columns[:4] == ["regiao_sigla", "estado_sigla", "municipio", "valor_de_venda"]
    assert dict(df.dtypes)["valor_de_venda"] == "string"

    rows = df.orderBy("estado_sigla").collect()
    assert [r.municipio for r in rows] == ["RIO BRANCO", "MACAPÁ"]
    assert {r._dataset for r in rows} == {"gasolina-etanol"}
    assert {r._period for r in rows} == {"2024-06"}
    assert all(r._source_file.endswith("2024-06__abcdef012345.csv.gz") for r in rows)
    assert all(r._ingested_at is not None and r._source_modified_at is not None for r in rows)


def test_technical_columns_are_not_renamed(spark):
    df = spark.createDataFrame([("x", "{}")], ["Nome da Rua", "_rescued_data"])
    assert normalize_columns(df).columns == ["nome_da_rua", "_rescued_data"]


def test_headers_colliding_after_snake_case_fail(spark):
    df = spark.createDataFrame([("a", "b")], ["Município", "MUNICIPIO"])
    with pytest.raises(ValueError, match="municipio"):
        normalize_columns(df)
