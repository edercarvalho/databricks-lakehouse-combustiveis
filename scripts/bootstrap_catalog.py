"""Cria o catálogo do ambiente no Unity Catalog, uma vez, antes do primeiro deploy.

No Free Edition a API de catálogos (usada pelo bundle) exige um storage root, que não existe.
O armazenamento padrão da conta só é aceito por SQL, então o catálogo é criado aqui, num
SQL warehouse, e o bundle cuida do resto (schemas, Volume, pipeline, jobs).

Uso:
    uv run python scripts/bootstrap_catalog.py anp_dev
    uv run python scripts/bootstrap_catalog.py anp --profile DEFAULT
"""

from __future__ import annotations

import argparse
import re
import time

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementState

_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_RUNNING = (StatementState.PENDING, StatementState.RUNNING)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("catalog", help="nome do catálogo, ex.: anp_dev")
    parser.add_argument("--profile", help="perfil do ~/.databrickscfg")
    parser.add_argument("--warehouse-id", help="padrão: o primeiro SQL warehouse do workspace")
    args = parser.parse_args()
    if not _NAME_RE.match(args.catalog):
        raise SystemExit(f"nome de catálogo inválido: {args.catalog}")

    w = WorkspaceClient(profile=args.profile)
    warehouse_id = args.warehouse_id or next(iter(w.warehouses.list())).id
    response = w.statement_execution.execute_statement(
        warehouse_id=warehouse_id,
        statement=(
            f"CREATE CATALOG IF NOT EXISTS {args.catalog} "
            "COMMENT 'Lakehouse de preços de combustíveis da ANP (dados abertos)'"
        ),
        wait_timeout="50s",
    )
    # Warehouse desligado pode levar mais que o wait_timeout para ligar.
    deadline = time.monotonic() + 300
    while response.status and response.status.state in _RUNNING and time.monotonic() < deadline:
        time.sleep(5)
        response = w.statement_execution.get_statement(response.statement_id)
    state = response.status.state if response.status else None
    if state != StatementState.SUCCEEDED:
        error = response.status.error.message if response.status and response.status.error else state
        raise SystemExit(f"falha ao criar o catálogo {args.catalog}: {error}")
    print(f"catálogo {args.catalog} pronto")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
