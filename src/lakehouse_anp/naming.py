"""Normalização de nomes, sem dependência de Spark (usada também na ingestão local)."""

from __future__ import annotations

import re
import unicodedata


def snake_case(name: str) -> str:
    """'Regiao - Sigla' -> 'regiao_sigla'; 'Município' -> 'municipio'."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", ascii_name.strip().lower()).strip("_")
