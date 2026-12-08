"""Conexão com o PostgreSQL e criação do esquema.

A URL de conexão vem da variável DATABASE_URL (ou do arquivo backend/.env), ex.:
    DATABASE_URL=postgresql://govtrack:SUA_SENHA@localhost:5432/govtrack

Uso:
    python -m etl.db init     # cria/atualiza as tabelas (db/schema.sql)
    python -m etl.db check    # testa a conexão e mostra a contagem das tabelas
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

from . import config

DIR_BACKEND = Path(__file__).resolve().parents[1]
SCHEMA_SQL = DIR_BACKEND / "db" / "schema.sql"

# GOVTRACK_ENV_FILE permite apontar para outro banco, ex.: backend/.env.producao (Neon)
ARQUIVO_ENV = Path(os.environ.get("GOVTRACK_ENV_FILE", DIR_BACKEND / ".env"))
load_dotenv(ARQUIVO_ENV)


def database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit(
            "DATABASE_URL não definida. Crie o arquivo backend/.env com:\n"
            "DATABASE_URL=postgresql://govtrack:SUA_SENHA@localhost:5432/govtrack"
        )
    return url


def conectar() -> psycopg.Connection:
    return psycopg.connect(database_url())


def init() -> None:
    with conectar() as conn:
        conn.execute(SCHEMA_SQL.read_text(encoding="utf-8"))
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO modalidade (id, nome) VALUES (%s, %s) "
                "ON CONFLICT (id) DO UPDATE SET nome = EXCLUDED.nome",
                list(config.MODALIDADES.items()),
            )
    print("Esquema aplicado com sucesso.")


def check() -> None:
    tabelas = ["orgao", "unidade", "fornecedor", "contratacao", "contrato", "raw.contratacao", "raw.contrato"]
    with conectar() as conn:
        versao = conn.execute("SHOW server_version").fetchone()[0]
        print(f"Conectado ao PostgreSQL {versao}")
        for t in tabelas:
            try:
                n = conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
                print(f"  {t:<18} {n:>8,}")
            except psycopg.errors.UndefinedTable:
                conn.rollback()
                print(f"  {t:<18} (não existe; rode 'python -m etl.db init')")


def papel_leitura() -> None:
    """Cria/atualiza o usuário somente leitura da API (govtrack_leitura) com senha aleatória.

    A URL de conexão é gravada em <arquivo env>.api (fora do Git), para ser copiada para a
    variável API_DATABASE_URL do servidor. A senha não é exibida.
    """
    import secrets
    import string
    from urllib.parse import urlsplit, urlunsplit

    from psycopg import sql

    senha = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(32))
    papel = "govtrack_leitura"
    with conectar() as conn:
        banco = conn.execute("SELECT current_database()").fetchone()[0]
        existe = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (papel,)).fetchone()
        acao = "ALTER" if existe else "CREATE"
        conn.execute(sql.SQL(acao + " ROLE {} LOGIN PASSWORD {}").format(sql.Identifier(papel), sql.Literal(senha)))
        for comando in (
            "GRANT CONNECT ON DATABASE {db} TO {p}",
            "GRANT USAGE ON SCHEMA public, raw TO {p}",
            "GRANT SELECT ON ALL TABLES IN SCHEMA public, raw TO {p}",
            "ALTER DEFAULT PRIVILEGES IN SCHEMA public, raw GRANT SELECT ON TABLES TO {p}",
            "ALTER ROLE {p} SET default_transaction_read_only = on",
            "ALTER ROLE {p} SET statement_timeout = '15s'",
        ):
            conn.execute(sql.SQL(comando).format(db=sql.Identifier(banco), p=sql.Identifier(papel)))

    partes = urlsplit(database_url())
    servidor = partes.netloc.rsplit("@", 1)[1]
    url_api = urlunsplit(partes._replace(netloc=f"{papel}:{senha}@{servidor}"))
    destino = ARQUIVO_ENV.with_name(ARQUIVO_ENV.name + ".api")
    destino.write_text(f"API_DATABASE_URL={url_api}\n", encoding="utf-8")
    print(f"Papel {papel} pronto (somente leitura, timeout 15s). URL gravada em {destino}")


if __name__ == "__main__":
    comandos = {"init": init, "check": check, "papel-leitura": papel_leitura}
    if len(sys.argv) != 2 or sys.argv[1] not in comandos:
        sys.exit("Uso: python -m etl.db [init|check|papel-leitura]")
    comandos[sys.argv[1]]()
