"""Prepara o CSV da ANP para a landing: UTF-8, sem BOM, quebras de linha \\n, compactado.

O conteúdo das linhas não é alterado. A única transformação é de codificação: o Auto Loader
lê todos os arquivos de um caminho com uma codificação só, e a ANP não documenta a que usa.
Os arquivos de 2023 em diante vêm em UTF-8; a detecção cobre um eventual arquivo em latin-1
sem corromper acentos na bronze.
"""

from __future__ import annotations

import gzip
import hashlib
from dataclasses import dataclass

from lakehouse_anp.naming import snake_case

from .catalog import SourceFile


class SchemaDriftError(ValueError):
    pass


@dataclass(frozen=True)
class Prepared:
    data: bytes  # CSV UTF-8 compactado com gzip
    sha256: str  # hash do CSV UTF-8 (antes da compactação)
    encoding: str  # codificação detectada na origem
    extra_columns: list[str]  # colunas novas na origem (seguem para a bronze por evolução de schema)


def detect_encoding(raw: bytes) -> str:
    try:
        raw.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        return "latin-1"


def header_columns(text: str) -> list[str]:
    first = text.split("\n", 1)[0]
    return [snake_case(c) for c in first.split(";")]


def check_header(columns: list[str], expected: list[str]) -> list[str]:
    """Falha se faltar coluna do contrato; devolve as colunas a mais."""
    if missing := [c for c in expected if c not in columns]:
        raise SchemaDriftError(f"colunas do contrato ausentes na origem: {missing}")
    return [c for c in columns if c not in expected]


def prepare(raw: bytes, expected_columns: list[str]) -> Prepared:
    encoding = detect_encoding(raw)
    text = raw.decode(encoding).lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")
    extra = check_header(header_columns(text), expected_columns)
    utf8 = text.encode("utf-8")
    return Prepared(
        data=gzip.compress(utf8, mtime=0),  # mtime fixo: mesmo conteúdo, mesmos bytes
        sha256=hashlib.sha256(utf8).hexdigest(),
        encoding=encoding,
        extra_columns=extra,
    )


def landing_name(sf: SourceFile, sha256: str) -> str:
    """Nome no Volume. O hash no nome faz cada versão publicada pela ANP virar um arquivo novo.

    O Auto Loader ignora arquivos já vistos, mesmo que sobrescritos. Com o hash no nome, um
    reenvio idêntico é pulado e uma revisão da ANP entra como arquivo novo, sem sobrescrever.
    """
    return f"{sf.dataset}/{sf.period}__{sha256[:12]}.csv.gz"
