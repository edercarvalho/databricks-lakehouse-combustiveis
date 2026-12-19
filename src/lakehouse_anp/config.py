"""Leitura e validação dos contratos de fonte (conf/sources/*.yml).

O pipeline só conhece colunas, tipos, chaves e regras através daqui. Um YAML inválido
falha na leitura, com mensagem clara, antes de qualquer dado ser processado.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

ACTIONS = ("warn", "drop", "fail")
PARSERS = ("trim_upper", "digits", "br_decimal", "br_date")
_TYPE_RE = re.compile(r"^(string|date|timestamp|int|bigint|double|boolean|decimal\(\d+,\s*\d+\))$")
_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Column:
    name: str
    source: str
    type: str
    parse: str | None = None


@dataclass(frozen=True)
class QualityRule:
    name: str
    rule: str
    action: str
    description: str = ""


@dataclass(frozen=True)
class Landing:
    path: str
    format: str
    options: dict[str, str]


@dataclass(frozen=True)
class SourceConfig:
    name: str
    description: str
    landing: Landing
    bronze_table: str
    silver_table: str
    keys: tuple[str, ...]
    sequence_by: str
    columns: tuple[Column, ...]
    quality: tuple[QualityRule, ...]
    sensitive_columns: tuple[str, ...]

    @property
    def expected_source_columns(self) -> list[str]:
        """Colunas que a origem precisa ter (as que seguem para a silver e as excluídas)."""
        return [c.source for c in self.columns] + list(self.sensitive_columns)

    def expectations(self, action: str) -> dict[str, str]:
        """Regras de uma ação no formato aceito por expect_all / expect_all_or_drop / expect_all_or_fail."""
        if action not in ACTIONS:
            raise ValueError(f"ação desconhecida: {action}")
        return {q.name: q.rule for q in self.quality if q.action == action}


def _require(data: dict[str, Any], key: str, where: str) -> Any:
    if key not in data or data[key] in (None, ""):
        raise ConfigError(f"{where}: campo obrigatório ausente: {key}")
    return data[key]


def _check_name(value: str, where: str) -> str:
    if not _NAME_RE.match(value):
        raise ConfigError(f"{where}: nome inválido '{value}' (use snake_case)")
    return value


def _duplicates(values: list[str]) -> set[str]:
    seen: set[str] = set()
    return {v for v in values if v in seen or seen.add(v)}


def parse_source(data: dict[str, Any], where: str = "contrato") -> SourceConfig:
    name = _check_name(_require(data, "name", where), where)
    where = f"{where} '{name}'"

    landing_raw = _require(data, "landing", where)
    landing = Landing(
        path=_require(landing_raw, "path", f"{where}.landing"),
        format=_require(landing_raw, "format", f"{where}.landing"),
        options={str(k): str(v) for k, v in (landing_raw.get("options") or {}).items()},
    )

    columns = []
    for i, raw in enumerate(_require(data, "columns", where)):
        cw = f"{where}.columns[{i}]"
        col = Column(
            name=_check_name(_require(raw, "name", cw), cw),
            source=_check_name(_require(raw, "source", cw), cw),
            type=str(_require(raw, "type", cw)),
            parse=raw.get("parse"),
        )
        if not _TYPE_RE.match(col.type):
            raise ConfigError(f"{cw}: tipo não suportado '{col.type}'")
        if col.parse is not None and col.parse not in PARSERS:
            raise ConfigError(f"{cw}: parse desconhecido '{col.parse}' (aceitos: {', '.join(PARSERS)})")
        columns.append(col)

    for field, values in (("name", [c.name for c in columns]), ("source", [c.source for c in columns])):
        if dup := _duplicates(values):
            raise ConfigError(f"{where}: colunas com {field} repetido: {sorted(dup)}")

    sensitive = [
        _check_name(_require(s, "source", f"{where}.sensitive_columns"), where)
        for s in data.get("sensitive_columns") or []
    ]
    if clash := set(sensitive) & {c.source for c in columns}:
        raise ConfigError(
            f"{where}: coluna marcada como sensível e também mapeada para a silver: {sorted(clash)}"
        )

    quality = []
    for i, raw in enumerate(data.get("quality") or []):
        qw = f"{where}.quality[{i}]"
        rule = QualityRule(
            name=_check_name(_require(raw, "name", qw), qw),
            rule=str(_require(raw, "rule", qw)),
            action=_require(raw, "action", qw),
            description=str(raw.get("description", "")).strip(),
        )
        if rule.action not in ACTIONS:
            raise ConfigError(f"{qw}: ação '{rule.action}' inválida (aceitas: {', '.join(ACTIONS)})")
        quality.append(rule)
    if dup := _duplicates([q.name for q in quality]):
        raise ConfigError(f"{where}: regras de qualidade com nome repetido: {sorted(dup)}")

    bronze = _require(data, "bronze", where)
    silver = _require(data, "silver", where)
    keys = tuple(_require(silver, "keys", f"{where}.silver"))
    if missing := set(keys) - {c.name for c in columns}:
        raise ConfigError(f"{where}.silver.keys: chaves que não são colunas da silver: {sorted(missing)}")

    return SourceConfig(
        name=name,
        description=" ".join(str(data.get("description", "")).split()),
        landing=landing,
        bronze_table=_check_name(_require(bronze, "table", f"{where}.bronze"), where),
        silver_table=_check_name(_require(silver, "table", f"{where}.silver"), where),
        keys=keys,
        sequence_by=_require(silver, "sequence_by", f"{where}.silver"),
        columns=tuple(columns),
        quality=tuple(quality),
        sensitive_columns=tuple(sensitive),
    )


def load_source(path: str | Path) -> SourceConfig:
    path = Path(path)
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ConfigError(f"{path.name}: o arquivo precisa ser um mapeamento YAML")
    return parse_source(data, where=path.name)


def load_sources(config_dir: str | Path) -> list[SourceConfig]:
    """Todos os contratos da pasta, em ordem de nome. Pasta sem contratos é erro."""
    paths = sorted(Path(config_dir).glob("*.yml"))
    if not paths:
        raise ConfigError(f"nenhum contrato encontrado em {config_dir}")
    sources = [load_source(p) for p in paths]
    if dup := _duplicates([s.name for s in sources]):
        raise ConfigError(f"fontes com nome repetido: {sorted(dup)}")
    return sources
