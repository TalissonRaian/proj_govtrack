"""Testes da lista/detalhe de contratos. Os de integração usam o banco de backend/.env."""
from datetime import date

import pytest

from app.contratos import link_contrato, link_licitacao, situacao
from tests.test_api import integracao


# ------------------------------------------------------------------ unitários
def test_links_pncp():
    assert link_contrato("05903125000145-2-000818/2026") == "https://pncp.gov.br/app/contratos/05903125000145/2026/818"
    assert link_licitacao("05903125000145-1-000308/2026") == "https://pncp.gov.br/app/editais/05903125000145/2026/308"
    # tipo trocado ou formato inválido não gera link
    assert link_contrato("05903125000145-1-000308/2026") is None
    assert link_licitacao("lixo") is None
    assert link_contrato(None) is None


def test_situacao():
    hoje = date(2026, 12, 8)
    assert situacao(None, hoje) == "sem_vigencia"
    assert situacao(date(2026, 12, 7), hoje) == "encerrado"
    assert situacao(date(2026, 12, 8), hoje) == "vencendo"
    assert situacao(date(2027, 1, 7), hoje) == "vencendo"
    assert situacao(date(2027, 1, 8), hoje) == "vigente"


# --------------------------------------------------------------- integração

NOV = {"inicio": "2026-11-01", "fim": "2026-11-30"}


@integracao
def test_lista_paginada_bate_com_resumo(client):
    resumo = client.get("/api/resumo", params=NOV).json()
    r = client.get("/api/contratos", params={**NOV, "por_pagina": 50, "pagina": 2}).json()
    assert r["total"] == resumo["contratos"]["qtd"]
    assert r["pagina"] == 2 and len(r["itens"]) == 50
    item = r["itens"][0]
    assert item["link_pncp"].startswith("https://pncp.gov.br/app/contratos/")
    assert item["indicador"]["nivel"] in {"normal", "acima", "muito_acima", "sem_base", "nao_informado"}
    assert item["situacao"] in {"vigente", "vencendo", "encerrado", "sem_vigencia"}


@integracao
def test_ordenacao_e_filtros(client):
    itens = client.get("/api/contratos", params={**NOV, "ordenar": "valor_desc", "por_pagina": 10}).json()["itens"]
    valores = [i["valor_global"] for i in itens]
    assert valores == sorted(valores, reverse=True)

    pvh = client.get("/api/contratos", params={**NOV, "municipio": "1100205"}).json()
    assert pvh["total"] == 514

    busca = client.get("/api/contratos", params={**NOV, "q": "medicamento"}).json()
    assert busca["total"] > 0
    assert all("medicament" in (i["objeto"] or "").lower() or "medicament" in (i["fornecedor"]["nome"] or "").lower()
               or "medicament" in (i["orgao"]["nome"] or "").lower() for i in busca["itens"])
    # sem acento encontra com acento
    assert client.get("/api/contratos", params={**NOV, "q": "aquisicao"}).json()["total"] == \
        client.get("/api/contratos", params={**NOV, "q": "aquisição"}).json()["total"]
    # caracteres curinga são tratados como texto
    assert client.get("/api/contratos", params={**NOV, "q": "%"}).json()["total"] < pvh["total"] * 3

    sinal = client.get("/api/contratos", params={**NOV, "nivel": "sinalizados"}).json()
    assert all(i["indicador"]["nivel"] in ("acima", "muito_acima") for i in sinal["itens"])

    emp = client.get("/api/contratos", params={**NOV, "tipo": "empenho"}).json()
    cont = client.get("/api/contratos", params={**NOV, "tipo": "contrato"}).json()
    assert emp["total"] + cont["total"] == pvh["total"] + (1039 - 514)

    for s in ("vigente", "encerrado"):
        r = client.get("/api/contratos", params={**NOV, "situacao": s}).json()
        assert all(i["situacao"] == s for i in r["itens"])


@integracao
def test_validacao(client):
    assert client.get("/api/contratos", params={"por_pagina": 500}).status_code == 422
    assert client.get("/api/contratos", params={"nivel": "irregular"}).status_code == 422
    assert client.get("/api/contratos", params={"categoria": "x;drop"}).status_code == 422


@integracao
def test_detalhe_e_404(client):
    item = client.get("/api/contratos", params={**NOV, "por_pagina": 1}).json()["itens"][0]
    d = client.get("/api/contratos/detalhe", params={"id": item["id"]}).json()
    assert d["id"] == item["id"] and d["link_pncp"] == item["link_pncp"]
    assert "unidade" in d and "valor_inicial" in d
    if d["licitacao"]:
        assert d["licitacao"]["link_pncp"].startswith("https://pncp.gov.br/app/editais/")
    assert client.get("/api/contratos/detalhe", params={"id": "00000000000000-2-000001/2026"}).status_code == 404


@integracao
def test_cpf_mascarado_na_lista(client):
    r = client.get("/api/contratos", params={"por_pagina": 100, "ordenar": "valor_asc"}).json()
    for i in r["itens"]:
        if i["fornecedor"]["tipo_pessoa"] == "PF":
            assert i["fornecedor"]["ni"].startswith("***")


@integracao
def test_resumo_atipicos_e_categorias(client):
    r = client.get("/api/atipicos/resumo", params=NOV).json()
    assert sum(r["contagem"].values()) == 1039
    assert all(m["indicador"]["nivel"] in ("acima", "muito_acima") for m in r["maiores"])
    cats = client.get("/api/contratos/categorias").json()
    assert any(c["codigo"] == "medicamentos" for c in cats)
