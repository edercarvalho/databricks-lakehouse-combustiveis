import copy
from pathlib import Path

import pytest
import yaml

from lakehouse_anp.config import ConfigError, load_source, load_sources, parse_source

CONF_DIR = Path(__file__).parents[1] / "conf" / "sources"


@pytest.fixture
def raw():
    with (CONF_DIR / "precos_revenda.yml").open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def test_real_contract_loads():
    src = load_source(CONF_DIR / "precos_revenda.yml")
    assert src.name == "precos_revenda"
    assert src.keys == ("cnpj_revenda", "produto", "data_coleta")
    assert "complemento" in src.expected_source_columns
    assert "complemento" not in {c.source for c in src.columns}
    assert src.landing.options["sep"] == ";"


def test_all_contracts_in_folder_load():
    assert [s.name for s in load_sources(CONF_DIR)] == ["precos_revenda"]


def test_expectations_grouped_by_action():
    src = load_source(CONF_DIR / "precos_revenda.yml")
    assert src.expectations("fail") == {"data_coleta_valida": "data_coleta IS NOT NULL"}
    assert set(src.expectations("drop")) == {"cnpj_com_14_digitos", "uf_com_2_letras", "preco_venda_positivo"}
    assert set(src.expectations("warn")) == {"preco_venda_plausivel"}
    with pytest.raises(ValueError):
        src.expectations("ignore")


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda d: d.pop("landing"), "landing"),
        (lambda d: d["columns"][0].update(type="varchar"), "tipo não suportado"),
        (lambda d: d["columns"][0].update(parse="magic"), "parse desconhecido"),
        (lambda d: d["columns"][1].update(name="regiao_sigla"), "name repetido"),
        (lambda d: d["quality"][0].update(action="explode"), "ação 'explode'"),
        (lambda d: d["silver"].update(keys=["nao_existe"]), "chaves que não são colunas"),
        (lambda d: d["sensitive_columns"].append({"source": "bairro"}), "sensível e também mapeada"),
        (lambda d: d["columns"][0].update(name="Regiao Sigla"), "snake_case"),
    ],
)
def test_invalid_contracts_fail_with_clear_message(raw, mutate, message):
    data = copy.deepcopy(raw)
    mutate(data)
    with pytest.raises(ConfigError, match=message):
        parse_source(data)


def test_empty_folder_is_an_error(tmp_path):
    with pytest.raises(ConfigError, match="nenhum contrato"):
        load_sources(tmp_path)
