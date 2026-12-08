"""Testes da API.

Os testes de filtro/máscara não precisam de banco. Os testes de integração usam o banco
configurado em backend/.env e são pulados se ele não estiver acessível.
"""
from datetime import date

import psycopg
import pytest

from app.filtros import Esfera, Filtros, mascarar_ni


# ------------------------------------------------------------------ unitários
def test_where_sem_filtros():
    assert Filtros(None, None, None, None, None).where("data_publicacao") == ("", {})


def test_where_com_todos_os_filtros():
    sql, p = Filtros(date(2026, 11, 1), date(2026, 11, 30), "1100205", "05903125000145", Esfera.municipal).where(
        "data_publicacao", ["proposta_aberta"]
    )
    assert sql.startswith("WHERE proposta_aberta AND data_publicacao >= %(inicio)s")
    assert p["fim_exclusivo"] == date(2026, 12, 1)  # fim é inclusivo
    assert p["municipio"] == "1100205" and p["orgao"] == "05903125000145" and p["esfera"] == "M"


def test_mascarar_cpf_e_manter_cnpj():
    assert mascarar_ni("12345678901", "PF") == "***.456.789-**"
    assert mascarar_ni("39423535000100", "PJ") == "39423535000100"
    assert mascarar_ni(None, "PF") is None


# --------------------------------------------------------------- integração
def _banco_disponivel() -> bool:
    try:
        from etl.db import database_url
        psycopg.connect(database_url(), connect_timeout=3).close()
        return True
    except BaseException:
        return False


integracao = pytest.mark.skipif(not _banco_disponivel(), reason="banco indisponível")


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
        yield c


@integracao
def test_resumo_novembro_bate_com_relatorio(client):
    r = client.get("/api/resumo", params={"inicio": "2026-11-01", "fim": "2026-11-30"})
    assert r.status_code == 200
    d = r.json()
    assert d["contratos"]["qtd"] == 1039
    assert d["contratos"]["valor_global"] == pytest.approx(218_855_893.32)
    assert d["contratacoes"]["qtd"] == 1185
    assert d["propostas_abertas"] == 309


@integracao
def test_ranking_municipios(client):
    d = client.get("/api/rankings/municipios", params={"limite": 3}).json()
    assert len(d) == 3
    assert d[0]["nome"] == "Porto Velho" and d[0]["qtd"] == 514


@integracao
def test_filtro_municipio_e_validacao(client):
    pvh = client.get("/api/resumo", params={"municipio": "1100205"}).json()
    assert pvh["contratos"]["qtd"] == 514
    assert client.get("/api/resumo", params={"municipio": "abc"}).status_code == 422
    assert client.get("/api/resumo", params={"inicio": "2026-11-30", "fim": "2026-11-01"}).status_code == 422
    assert client.get("/api/rankings/orgaos", params={"limite": 1000}).status_code == 422


@integracao
def test_fornecedores_pf_mascarados(client):
    for f in client.get("/api/rankings/fornecedores", params={"limite": 100, "ordenar": "qtd"}).json():
        if f["tipo_pessoa"] == "PF":
            assert f["ni"].startswith("***")


@integracao
def test_serie_modalidades_e_opcoes(client):
    serie = client.get("/api/serie-mensal", params={"inicio": "2026-11-01", "fim": "2026-11-30"}).json()
    assert serie == [s for s in serie if s["mes"] == "2026-11"] and serie[0]["contratos_qtd"] == 1039
    mods = client.get("/api/rankings/modalidades", params={"inicio": "2026-11-01", "fim": "2026-11-30"}).json()
    assert sum(m["qtd"] for m in mods) == 1185
    op = client.get("/api/filtros/opcoes").json()
    assert any(m["nome"] == "Porto Velho" for m in op["municipios"])
    assert client.get("/api/saude").json()["status"] == "ok"
