"""Pool de conexões da API.

Em produção, a API usa API_DATABASE_URL: um usuário somente leitura (govtrack_leitura) cujo
read-only e timeout são definidos no próprio papel (ALTER ROLE), porque o pooler do Neon não
aceita o parâmetro `options`. Localmente, sem essa variável, usa DATABASE_URL com as mesmas
proteções passadas na conexão.
"""
from __future__ import annotations

import logging
import os
from typing import Any
from urllib.parse import urlsplit

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from etl.db import database_url

log = logging.getLogger("govtrack.db")


def _normalizar(url: str | None) -> str | None:
    """Tolera erros comuns ao colar a variável no painel do servidor: espaços, aspas e o prefixo NOME=."""
    if not url:
        return None
    url = url.strip().strip("'\"").strip()
    if url.startswith("API_DATABASE_URL="):
        url = url.split("=", 1)[1].strip().strip("'\"")
    return url or None


_url_producao = _normalizar(os.environ.get("API_DATABASE_URL"))
_kwargs: dict[str, Any] = {"row_factory": dict_row}
if not _url_producao:
    _kwargs["options"] = "-c default_transaction_read_only=on -c statement_timeout=15000"
URL_BANCO = _url_producao or database_url()


def descrever_url(url: str) -> str:
    """Descrição segura da URL para logs (sem senha)."""
    try:
        p = urlsplit(url)
        return f"{p.scheme}://{p.username}:***@{p.hostname}:{p.port or 5432}{p.path} ({p.query or 'sem parâmetros'})"
    except ValueError:
        return f"URL inválida (começa com {url[:12]!r})"


def diagnosticar_conexao() -> None:
    """Tenta uma conexão direta na inicialização para que o motivo de falha apareça no log."""
    log.info("Banco: %s", descrever_url(URL_BANCO))
    try:
        with psycopg.connect(URL_BANCO, connect_timeout=15, **_kwargs) as conn:
            conn.execute("SELECT 1")
        log.info("Conexão com o banco OK")
    except Exception as exc:  # noqa: BLE001 - queremos registrar qualquer causa
        log.error("FALHA ao conectar ao banco: %s: %s", type(exc).__name__, str(exc).strip())


pool = ConnectionPool(
    URL_BANCO,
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
