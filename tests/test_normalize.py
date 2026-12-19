import gzip

import pytest

from anp_landing.catalog import SourceFile
from anp_landing.normalize import SchemaDriftError, landing_name, prepare

HEADER = (
    "Regiao - Sigla;Estado - Sigla;Municipio;Revenda;CNPJ da Revenda;Nome da Rua;Numero Rua;"
    "Complemento;Bairro;Cep;Produto;Data da Coleta;Valor de Venda;Valor de Compra;"
    "Unidade de Medida;Bandeira"
)
ROW = (
    "N;AC;CRUZEIRO DO SUL;AUTO POSTO SÃO JOSÉ;04.564.127/0001-23;RUA X;10;;CENTRO;69980-000;"
    "GASOLINA;01/06/2024;7,49;;R$ / litro;IPIRANGA"
)
EXPECTED = [
    "regiao_sigla", "estado_sigla", "municipio", "revenda", "cnpj_da_revenda", "nome_da_rua",
    "numero_rua", "complemento", "bairro", "cep", "produto", "data_da_coleta", "valor_de_venda",
    "valor_de_compra", "unidade_de_medida", "bandeira",
]  # fmt: skip


def csv(text, encoding="utf-8", newline="\r\n"):
    return text.replace("\n", newline).encode(encoding)


def unzip(prepared):
    return gzip.decompress(prepared.data).decode("utf-8")


def test_latin1_is_converted_to_utf8_without_changing_content():
    p = prepare(csv(f"{HEADER}\n{ROW}\n", "latin-1"), EXPECTED)
    assert p.encoding == "latin-1"
    assert unzip(p) == f"{HEADER}\n{ROW}\n"


def test_utf8_with_bom_and_crlf_is_normalized():
    p = prepare("﻿".encode() + csv(f"{HEADER}\n{ROW}\n"), EXPECTED)
    assert p.encoding == "utf-8"
    assert unzip(p).startswith("Regiao - Sigla;")
    assert "\r" not in unzip(p)


def test_same_content_same_bytes_and_hash_regardless_of_source_encoding():
    a = prepare(csv(f"{HEADER}\n{ROW}\n", "latin-1"), EXPECTED)
    b = prepare(csv(f"{HEADER}\n{ROW}\n", "utf-8", newline="\n"), EXPECTED)
    assert (a.sha256, a.data) == (b.sha256, b.data)


def test_missing_contract_column_fails():
    header = HEADER.replace(";Bandeira", "")
    with pytest.raises(SchemaDriftError, match="bandeira"):
        prepare(csv(f"{header}\n"), EXPECTED)


def test_extra_column_is_reported_not_rejected():
    p = prepare(csv(f"{HEADER};Horario da Coleta\n"), EXPECTED)
    assert p.extra_columns == ["horario_da_coleta"]


def test_landing_name_carries_period_and_content_hash():
    sf = SourceFile("gasolina-etanol", 2024, 6, "https://x/y.csv")
    assert landing_name(sf, "abcdef0123456789") == "gasolina-etanol/2024-06__abcdef012345.csv.gz"
