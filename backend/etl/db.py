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

load_dotenv(DIR_BACKEND / ".env")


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


if __name__ == "__main__":
    comandos = {"init": init, "check": check}
    if len(sys.argv) != 2 or sys.argv[1] not in comandos:
        sys.exit("Uso: python -m etl.db [init|check]")
    comandos[sys.argv[1]]()
