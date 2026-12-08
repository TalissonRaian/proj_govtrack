from datetime import date

import httpx
import pytest
import respx

from etl.pncp_client import PNCPClient, eh_da_uf, formatar_data

BASE = "https://pncp.gov.br/api/consulta"


def pagina(dados, numero, total_paginas):
    return {
        "data": dados,
        "totalRegistros": 999,
        "totalPaginas": total_paginas,
        "numeroPagina": numero,
        "paginasRestantes": total_paginas - numero,
        "empty": not dados,
    }


@pytest.fixture
def cli():
    c = PNCPClient(pausa=0, espera_max=0, max_tentativas=3)
    yield c
    c.fechar()


def test_formatar_data():
    assert formatar_data(date(2026, 1, 5)) == "20260105"


@respx.mock
def test_paginacao_percorre_todas_as_paginas(cli):
    def responder(request):
        n = int(request.url.params["pagina"])
        return httpx.Response(200, json=pagina([{"id": n}], n, 3))

    rota = respx.get(f"{BASE}/v1/contratos").mock(side_effect=responder)
    itens = list(cli.contratos(date(2026, 11, 1), date(2026, 11, 1)))

    assert [i["id"] for i in itens] == [1, 2, 3]
    assert rota.call_count == 3
    params = rota.calls[0].request.url.params
    assert params["dataInicial"] == "20261101"
    assert params["tamanhoPagina"] == "500"
    assert "cnpjOrgao" not in params  # parâmetros None não são enviados


@respx.mock
def test_retry_em_429_e_503(cli):
    rota = respx.get(f"{BASE}/v1/contratacoes/proposta").mock(
        side_effect=[
            httpx.Response(429),
            httpx.Response(503),
            httpx.Response(200, json=pagina([{"id": 1}], 1, 1)),
        ]
    )
    itens = list(cli.contratacoes_proposta(date(2026, 12, 31), uf="RO"))
    assert itens == [{"id": 1}]
    assert rota.call_count == 3
    assert rota.calls[-1].request.url.params["uf"] == "RO"


@respx.mock
def test_desiste_apos_max_tentativas(cli):
    respx.get(f"{BASE}/v1/contratos").mock(return_value=httpx.Response(500))
    with pytest.raises(httpx.HTTPStatusError):
        list(cli.contratos(date(2026, 11, 1), date(2026, 11, 1)))
    assert cli.stats.requisicoes == 3


@respx.mock
def test_erro_400_nao_repete(cli):
    rota = respx.get(f"{BASE}/v1/contratos").mock(return_value=httpx.Response(400, json={}))
    with pytest.raises(httpx.HTTPStatusError):
        list(cli.contratos(date(2026, 11, 1), date(2026, 11, 1)))
    assert rota.call_count == 1


@respx.mock
def test_204_vira_lista_vazia(cli):
    respx.get(f"{BASE}/v1/contratacoes/publicacao").mock(return_value=httpx.Response(204))
    assert list(cli.contratacoes_publicacao(date(2026, 11, 1), date(2026, 11, 30), 6, uf="RO")) == []


def test_filtro_por_uf():
    assert eh_da_uf({"unidadeOrgao": {"ufSigla": "RO"}}, "RO")
    assert eh_da_uf({"unidadeOrgao": {"ufSigla": "ro"}}, "RO")
    assert not eh_da_uf({"unidadeOrgao": {"ufSigla": "AC"}}, "RO")
    assert not eh_da_uf({"unidadeOrgao": None}, "RO")
    assert not eh_da_uf({}, "RO")
