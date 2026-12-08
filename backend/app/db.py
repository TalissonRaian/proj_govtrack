"""Pool de conexões da API."""
from __future__ import annotations

from typing import Any

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from etl.db import database_url

pool = ConnectionPool(
    database_url(),
    min_size=1,
    max_size=10,
    open=False,
    kwargs={"row_factory": dict_row, "options": "-c default_transaction_read_only=on -c statement_timeout=15000"},
)


def consultar(sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    with pool.connection() as conn:
        return conn.execute(sql, params or {}).fetchall()


def consultar_um(sql: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    linhas = consultar(sql, params)
    return linhas[0] if linhas else {}
