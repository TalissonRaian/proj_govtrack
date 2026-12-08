"""Pool de conexões da API.

Em produção, a API usa API_DATABASE_URL: um usuário somente leitura (govtrack_leitura) cujo
read-only e timeout são definidos no próprio papel (ALTER ROLE), porque o pooler do Neon não
aceita o parâmetro `options`. Localmente, sem essa variável, usa DATABASE_URL com as mesmas
proteções passadas na conexão.
"""
from __future__ import annotations

import os
from typing import Any

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from etl.db import database_url

_url_producao = os.environ.get("API_DATABASE_URL")
_kwargs: dict[str, Any] = {"row_factory": dict_row}
if not _url_producao:
    _kwargs["options"] = "-c default_transaction_read_only=on -c statement_timeout=15000"

pool = ConnectionPool(
    _url_producao or database_url(),
    min_size=1,
    max_size=5,
    open=False,
    kwargs=_kwargs,
    check=ConnectionPool.check_connection,  # descarta conexões encerradas pelo servidor (Neon suspende quando ocioso)
)


def consultar(sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    with pool.connection() as conn:
        return conn.execute(sql, params or {}).fetchall()


def consultar_um(sql: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    linhas = consultar(sql, params)
    return linhas[0] if linhas else {}
