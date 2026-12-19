"""Camada bronze: uma streaming table por contrato em conf/sources, lida com Auto Loader.

O código não conhece nenhuma fonte em particular. Para cada YAML da pasta de contratos,
define uma tabela que lê de forma incremental o caminho da fonte no Volume de landing.

Auto Loader (cloudFiles):
- só lê arquivos novos; o pipeline guarda o checkpoint e o schema inferido;
- inferColumnTypes=false: tudo chega como texto, a tipagem é da silver;
- schemaEvolutionMode=addNewColumns: coluna nova na origem entra na bronze sem intervenção;
- rescuedDataColumn: valor que não couber no schema vai para _rescued_data em vez de sumir.
"""

from pyspark import pipelines as dp
from pyspark.sql import SparkSession

from lakehouse_anp.bronze import RESCUED_COLUMN, to_bronze
from lakehouse_anp.config import SourceConfig, load_sources

spark = SparkSession.getActiveSession()
CONFIG_DIR = spark.conf.get("lakehouse.config_dir")
LANDING_ROOT = spark.conf.get("lakehouse.landing_root")


def define_bronze(source: SourceConfig) -> None:
    @dp.table(
        name=source.bronze_table,
        comment=f"[bronze] {source.description}",
        table_properties={"quality": "bronze"},
        cluster_by=["_dataset", "_period"],
    )
    @dp.expect("arquivo_de_origem_conhecido", "_source_file IS NOT NULL")
    @dp.expect("linha_sem_dado_resgatado", f"{RESCUED_COLUMN} IS NULL")
    def bronze():
        stream = (
            spark.readStream.format("cloudFiles")
            .option("cloudFiles.format", source.landing.format)
            .option("cloudFiles.inferColumnTypes", "false")
            .option("cloudFiles.schemaEvolutionMode", "addNewColumns")
            .option("rescuedDataColumn", RESCUED_COLUMN)
            .options(**source.landing.options)
            .load(f"{LANDING_ROOT}/{source.landing.path}")
        )
        return to_bronze(stream)


for _source in load_sources(CONFIG_DIR):
    define_bronze(_source)
