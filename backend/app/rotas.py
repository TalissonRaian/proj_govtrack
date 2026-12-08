"""Rotas da API do Govtrack: resumo, série mensal, rankings e opções de filtro.

Base temporal: data de publicação no PNCP (a mesma usada na coleta).
"""
from __future__ import annotations

from enum import Enum
from typing import Annotated, Any

from fastapi import APIRouter, Query

from .db import consultar, consultar_um
from .filtros import FiltrosDep, mascarar_ni

router = APIRouter(prefix="/api")

Limite = Annotated[int, Query(ge=1, le=100, description="Quantidade de itens no ranking")]


class Ordenacao(str, Enum):
    valor = "valor"
    qtd = "qtd"


OrdenarPor = Annotated[Ordenacao, Query(description="Ordenar por valor somado ou por quantidade")]


def _f(v: Any) -> float:
    return float(v or 0)


# ---------------------------------------------------------------------- saúde
@router.get("/saude", tags=["sistema"])
def saude() -> dict:
    ultima = consultar_um(
        "SELECT finalizado_em, detalhes FROM etl_execucao WHERE finalizado_em IS NOT NULL "
        "ORDER BY finalizado_em DESC LIMIT 1"
    )
    return {"status": "ok", "ultima_carga": ultima.get("finalizado_em"), "detalhes_carga": ultima.get("detalhes")}


# --------------------------------------------------------------------- resumo
@router.get("/resumo", tags=["painel"])
def resumo(f: FiltrosDep) -> dict:
    where_c, p_c = f.where("data_publicacao")
    c = consultar_um(
        f"""SELECT count(*) AS qtd, sum(valor_global) AS valor,
                   count(DISTINCT fornecedor_ni) AS fornecedores, count(DISTINCT orgao_cnpj) AS orgaos
            FROM vw_contrato {where_c}""",
        p_c,
    )
    where_l, p_l = f.where("data_publicacao")
    l = consultar_um(
        f"SELECT count(*) AS qtd, sum(valor_estimado) AS valor FROM vw_contratacao {where_l}", p_l
    )
    # propostas abertas não dependem do período, só dos filtros de local/órgão
    where_a, p_a = f.__class__(None, None, f.municipio, f.orgao, f.esfera).where(
        "data_publicacao", ["proposta_aberta"]
    )
    a = consultar_um(f"SELECT count(*) AS qtd FROM vw_contratacao {where_a}", p_a)
    return {
        "contratos": {"qtd": c["qtd"], "valor_global": _f(c["valor"]),
                      "fornecedores": c["fornecedores"], "orgaos": c["orgaos"]},
        "contratacoes": {"qtd": l["qtd"], "valor_estimado": _f(l["valor"])},
        "propostas_abertas": a["qtd"],
    }


@router.get("/serie-mensal", tags=["painel"])
def serie_mensal(f: FiltrosDep) -> list[dict]:
    where_c, p = f.where("data_publicacao")
    where_l, _ = f.where("data_publicacao")
    linhas = consultar(
        f"""WITH c AS (SELECT date_trunc('month', data_publicacao) AS mes, count(*) AS qtd,
                              sum(valor_global) AS valor
                       FROM vw_contrato {where_c} GROUP BY 1),
                 l AS (SELECT date_trunc('month', data_publicacao) AS mes, count(*) AS qtd,
                              sum(valor_estimado) AS valor
                       FROM vw_contratacao {where_l} GROUP BY 1)
            SELECT coalesce(c.mes, l.mes) AS mes,
                   coalesce(c.qtd, 0) AS contratos_qtd, c.valor AS contratos_valor,
                   coalesce(l.qtd, 0) AS contratacoes_qtd, l.valor AS contratacoes_valor
            FROM c FULL JOIN l ON l.mes = c.mes ORDER BY 1""",
        p,
    )
    return [
        {"mes": r["mes"].strftime("%Y-%m"), "contratos_qtd": r["contratos_qtd"],
         "contratos_valor": _f(r["contratos_valor"]), "contratacoes_qtd": r["contratacoes_qtd"],
         "contratacoes_valor": _f(r["contratacoes_valor"])}
        for r in linhas
    ]


# ------------------------------------------------------------------- rankings
def _ranking_contratos(f, grupo: str, campos: str, ordenar: Ordenacao, limite: int) -> list[dict]:
    where, p = f.where("data_publicacao")
    ordem = "valor" if ordenar == Ordenacao.valor else "qtd"
    p["limite"] = limite
    return consultar(
        f"""SELECT {campos}, count(*) AS qtd, sum(valor_global) AS valor
            FROM vw_contrato {where} GROUP BY {grupo}
            ORDER BY {ordem} DESC NULLS LAST LIMIT %(limite)s""",
        p,
    )


@router.get("/rankings/orgaos", tags=["rankings"])
def ranking_orgaos(f: FiltrosDep, ordenar: OrdenarPor = Ordenacao.valor, limite: Limite = 10) -> list[dict]:
    linhas = _ranking_contratos(
        f, "orgao_cnpj, orgao_nome, esfera_id",
        "orgao_cnpj AS cnpj, orgao_nome AS nome, esfera_id AS esfera", ordenar, limite,
    )
    return [{**r, "valor": _f(r["valor"])} for r in linhas]


@router.get("/rankings/municipios", tags=["rankings"])
def ranking_municipios(f: FiltrosDep, ordenar: OrdenarPor = Ordenacao.valor, limite: Limite = 10) -> list[dict]:
    linhas = _ranking_contratos(
        f, "municipio_ibge, municipio_nome", "municipio_ibge AS ibge, municipio_nome AS nome", ordenar, limite
    )
    return [{**r, "valor": _f(r["valor"])} for r in linhas]


@router.get("/rankings/fornecedores", tags=["rankings"])
def ranking_fornecedores(f: FiltrosDep, ordenar: OrdenarPor = Ordenacao.valor, limite: Limite = 10) -> list[dict]:
    linhas = _ranking_contratos(
        f, "fornecedor_ni, fornecedor_nome, fornecedor_tipo",
        "fornecedor_ni AS ni, fornecedor_nome AS nome, fornecedor_tipo AS tipo_pessoa", ordenar, limite,
    )
    return [
        {**r, "ni": mascarar_ni(r["ni"], r["tipo_pessoa"]), "valor": _f(r["valor"])} for r in linhas
    ]


@router.get("/rankings/modalidades", tags=["rankings"])
def ranking_modalidades(f: FiltrosDep, ordenar: OrdenarPor = Ordenacao.qtd) -> list[dict]:
    """Licitações/contratações por modalidade (contratos não trazem a modalidade no PNCP)."""
    where, p = f.where("data_publicacao")
    ordem = "valor" if ordenar == Ordenacao.valor else "qtd"
    linhas = consultar(
        f"""SELECT modalidade_id AS id, modalidade_nome AS nome, count(*) AS qtd,
                   sum(valor_estimado) AS valor
            FROM vw_contratacao {where} GROUP BY 1, 2 ORDER BY {ordem} DESC NULLS LAST""",
        p,
    )
    return [{**r, "valor": _f(r["valor"])} for r in linhas]


# ------------------------------------------------------- opções dos filtros
@router.get("/filtros/opcoes", tags=["sistema"])
def opcoes_filtros() -> dict:
    return {
        "municipios": consultar(
            "SELECT DISTINCT municipio_ibge AS ibge, municipio_nome AS nome FROM unidade "
            "WHERE uf = 'RO' AND municipio_ibge IS NOT NULL ORDER BY nome"
        ),
        "orgaos": consultar(
            "SELECT DISTINCT o.cnpj, o.razao_social AS nome, o.esfera_id AS esfera FROM orgao o "
            "JOIN unidade u ON u.orgao_cnpj = o.cnpj WHERE u.uf = 'RO' ORDER BY nome"
        ),
        "periodo": consultar_um(
            "SELECT min(data_publicacao)::date AS inicio, max(data_publicacao)::date AS fim FROM contrato"
        ),
    }
