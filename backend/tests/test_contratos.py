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


@integracao
def test_busca_fornecedor_por_nome_e_cnpj(client):
    top = client.get("/api/rankings/fornecedores", params={**NOV, "limite": 1}).json()[0]
    nome, cnpj = top["nome"], top["ni"]
    # nome parcial, sem acento e em minúsculas
    r = client.get("/api/fornecedores/busca", params={"q": nome.split()[0].lower()}).json()
    assert any(x["ni"] == cnpj for x in r)
    # CNPJ formatado e só o prefixo
    fmt = f"{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:]}"
    assert client.get("/api/fornecedores/busca", params={"q": fmt}).json()[0]["ni"] == cnpj
    assert any(x["ni"] == cnpj for x in client.get("/api/fornecedores/busca", params={"q": cnpj[:8]}).json())
    assert client.get("/api/fornecedores/busca", params={"q": "ab"}).status_code == 422


@integracao
def test_cpf_nao_e_buscavel_por_numero(client):
    from etl.db import conectar
    with conectar() as c:
        pf = c.execute("SELECT f.ni FROM fornecedor f JOIN contrato ct ON ct.fornecedor_ni = f.ni WHERE f.tipo_pessoa = 'PF' LIMIT 1").fetchone()
    if not pf:
        pytest.skip("sem fornecedor pessoa física no banco")
    assert client.get("/api/fornecedores/busca", params={"q": pf[0]}).json() == []
    assert client.get("/api/contratos", params={"fornecedor": pf[0][:11]}).status_code == 422


@integracao
def test_resumo_fornecedor_bate_com_lista(client):
    cnpj = client.get("/api/rankings/fornecedores", params={**NOV, "limite": 1}).json()[0]["ni"]
    res = client.get("/api/fornecedores/resumo", params={**NOV, "ni": cnpj}).json()
    lista = client.get("/api/contratos", params={**NOV, "fornecedor": cnpj, "por_pagina": 100}).json()
    assert res["qtd"] == lista["total"]
    assert res["valor"] == pytest.approx(sum(i["valor_global"] or 0 for i in lista["itens"]))
    assert all(i["fornecedor"]["ni"] == cnpj for i in lista["itens"])
    assert client.get("/api/fornecedores/resumo", params={"ni": "123"}).status_code == 422
    assert client.get("/api/fornecedores/resumo", params={"ni": "00000000000000"}).status_code == 404


@integracao
def test_detalhe_com_itens_e_indicador_por_item(client):
    from etl.db import conectar
    with conectar() as c:
        r = c.execute("SELECT numero_controle_pncp FROM contrato_indicador_itens WHERE n_itens_comparados > 0 LIMIT 1").fetchone()
    if not r:
        pytest.skip("nenhum contrato com itens comparados no banco")
    d = client.get("/api/contratos/detalhe", params={"id": r[0]}).json()
    assert d["indicador"]["base"] == "itens"
    assert d["itens"] and all("comparacao" in i and i["valor_unitario"] is not None for i in d["itens"])
    assert any(i["comparacao"]["mediana_unitaria"] for i in d["itens"])
    resumo = client.get("/api/atipicos/resumo").json()
    assert resumo["por_base"]["itens"] > 0
    # o filtro de nível usa o indicador final (itens quando houver)
    sinal = client.get("/api/contratos", params={"nivel": "sinalizados", "por_pagina": 100}).json()
    assert all(i["indicador"]["nivel"] in ("acima", "muito_acima") for i in sinal["itens"])
