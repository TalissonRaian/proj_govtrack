"""Rotas de contratos: lista com filtros, detalhe cadastral, links para o PNCP e indicador de valor atípico."""
from __future__ import annotations

import re
from datetime import date, timedelta
from enum import Enum
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query

from etl.categorias import ROTULOS as ROTULOS_CATEGORIA

from .db import consultar, consultar_um
from .filtros import FiltrosDep, mascarar_ni

router = APIRouter(prefix="/api", tags=["contratos"])

# ------------------------------------------------------------ links do PNCP
_ID_PNCP = re.compile(r"^(\d{14})-(\d)-(\d+)/(\d{4})$")


def _link(numero_controle: str | None, tipo: str, caminho: str) -> str | None:
    m = _ID_PNCP.match(numero_controle or "")
    if not m or m.group(2) != tipo:
        return None
    cnpj, _, seq, ano = m.groups()
    return f"https://pncp.gov.br/app/{caminho}/{cnpj}/{ano}/{int(seq)}"


def link_contrato(numero_controle: str | None) -> str | None:
    """'05903125000145-2-000818/2026' -> https://pncp.gov.br/app/contratos/05903125000145/2026/818"""
    return _link(numero_controle, "2", "contratos")


def link_licitacao(numero_controle_compra: str | None) -> str | None:
    """'05903125000145-1-000308/2026' -> https://pncp.gov.br/app/editais/05903125000145/2026/308"""
    return _link(numero_controle_compra, "1", "editais")


# ----------------------------------------------------------------- situação
DIAS_VENCENDO = 30
SQL_SITUACAO = f"""CASE WHEN vigencia_fim IS NULL THEN 'sem_vigencia'
                        WHEN vigencia_fim < current_date THEN 'encerrado'
                        WHEN vigencia_fim <= current_date + {DIAS_VENCENDO} THEN 'vencendo'
                        ELSE 'vigente' END"""


def situacao(vigencia_fim: date | None, hoje: date | None = None) -> str:
    hoje = hoje or date.today()
    if vigencia_fim is None:
        return "sem_vigencia"
    if vigencia_fim < hoje:
        return "encerrado"
    if vigencia_fim <= hoje + timedelta(days=DIAS_VENCENDO):
        return "vencendo"
    return "vigente"


# ---------------------------------------------------------------- parâmetros
class Situacao(str, Enum):
    vigente = "vigente"
    vencendo = "vencendo"
    encerrado = "encerrado"
    sem_vigencia = "sem_vigencia"


class Nivel(str, Enum):
    normal = "normal"
    acima = "acima"
    muito_acima = "muito_acima"
    sinalizados = "sinalizados"  # acima + muito_acima
    sem_base = "sem_base"
    nao_informado = "nao_informado"


class Tipo(str, Enum):
    contrato = "contrato"
    empenho = "empenho"


class Ordem(str, Enum):
    data_desc = "data_desc"
    valor_desc = "valor_desc"
    valor_asc = "valor_asc"
    razao_desc = "razao_desc"


ORDENS = {
    Ordem.data_desc: "data_publicacao DESC NULLS LAST, numero_controle_pncp",
    Ordem.valor_desc: "valor_global DESC NULLS LAST, numero_controle_pncp",
    Ordem.valor_asc: "valor_global ASC NULLS LAST, numero_controle_pncp",
    Ordem.razao_desc: "indicador_razao DESC NULLS LAST, valor_global DESC NULLS LAST, numero_controle_pncp",
}

BASE = f"SELECT *, {SQL_SITUACAO} AS situacao FROM vw_contrato_completo"


def _escapar_like(texto: str) -> str:
    return texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _num(v: Any) -> float | None:
    return float(v) if v is not None else None


def _indicador(r: dict[str, Any]) -> dict[str, Any]:
    cat = r.get("categoria")
    return {
        "nivel": r["indicador_nivel"],
        "categoria": cat,
        "categoria_nome": ROTULOS_CATEGORIA.get(cat) if cat else None,
        "n_grupo": r.get("indicador_n_grupo"),
        "mediana_grupo": _num(r.get("indicador_mediana")),
        "razao_mediana": _num(r.get("indicador_razao")),
        "comparado_com_tipo": "|" in (r.get("indicador_grupo") or ""),
    }


def _resumo(r: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": r["numero_controle_pncp"],
        "numero_contrato": r["numero_contrato"],
        "tipo": r["tipo_contrato"],
        "objeto": r["objeto"],
        "valor_global": _num(r["valor_global"]),
        "data_publicacao": r["data_publicacao"],
        "data_assinatura": r["data_assinatura"],
        "vigencia_inicio": r["vigencia_inicio"],
        "vigencia_fim": r["vigencia_fim"],
        "situacao": r["situacao"],
        "orgao": {"cnpj": r["orgao_cnpj"], "nome": r["orgao_nome"], "esfera": r["esfera_id"]},
        "municipio": r["municipio_nome"],
        "fornecedor": {
            "ni": mascarar_ni(r["fornecedor_ni"], r["fornecedor_tipo"]),
            "nome": r["fornecedor_nome"],
            "tipo_pessoa": r["fornecedor_tipo"],
        },
        "indicador": _indicador(r),
        "link_pncp": link_contrato(r["numero_controle_pncp"]),
    }


# ---------------------------------------------------------------------- lista
@router.get("/contratos")
def listar_contratos(
    f: FiltrosDep,
    q: Annotated[str | None, Query(max_length=120, description="Texto no objeto, fornecedor ou órgão")] = None,
    fornecedor: Annotated[str | None, Query(pattern=r"^\d{14}$", description="CNPJ do fornecedor")] = None,
    tipo: Tipo | None = None,
    situacao_: Annotated[Situacao | None, Query(alias="situacao")] = None,
    nivel: Nivel | None = None,
    categoria: Annotated[str | None, Query(pattern=r"^[a-z_]{2,40}$")] = None,
    valor_min: Annotated[float | None, Query(ge=0)] = None,
    valor_max: Annotated[float | None, Query(ge=0)] = None,
    ordenar: Ordem = Ordem.data_desc,
    pagina: Annotated[int, Query(ge=1, le=10_000)] = 1,
    por_pagina: Annotated[int, Query(ge=1, le=100)] = 25,
) -> dict:
    extra: list[str] = []
    params: dict[str, Any] = {}
    if q and q.strip():
        extra.append(
            "unaccent(lower(coalesce(objeto,'') || ' ' || coalesce(fornecedor_nome,'') || ' ' || coalesce(orgao_nome,''))) "
            "LIKE unaccent(lower(%(q)s))"
        )
        params["q"] = f"%{_escapar_like(q.strip())}%"
    if fornecedor:
        extra.append("fornecedor_ni = %(fornecedor)s")
        params["fornecedor"] = fornecedor
    if tipo:
        extra.append("coalesce(tipo_contrato, '') " + ("ILIKE" if tipo == Tipo.empenho else "NOT ILIKE") + " '%%empenho%%'")
    if situacao_:
        extra.append(f"({SQL_SITUACAO}) = %(situacao)s")
        params["situacao"] = situacao_.value
    if nivel:
        if nivel == Nivel.sinalizados:
            extra.append("indicador_nivel IN ('acima', 'muito_acima')")
        else:
            extra.append("indicador_nivel = %(nivel)s")
            params["nivel"] = nivel.value
    if categoria:
        extra.append("categoria = %(categoria)s")
        params["categoria"] = categoria
    if valor_min is not None:
        extra.append("valor_global >= %(valor_min)s")
        params["valor_min"] = valor_min
    if valor_max is not None:
        extra.append("valor_global <= %(valor_max)s")
        params["valor_max"] = valor_max

    where, p = f.where("data_publicacao", extra)
    p.update(params)
    total = consultar_um(f"SELECT count(*) AS n FROM vw_contrato_completo {where}", p)["n"]
    p.update({"limite": por_pagina, "deslocamento": (pagina - 1) * por_pagina})
    linhas = consultar(
        f"SELECT * FROM ({BASE} {where}) t ORDER BY {ORDENS[ordenar]} LIMIT %(limite)s OFFSET %(deslocamento)s", p
    )
    return {"total": total, "pagina": pagina, "por_pagina": por_pagina, "itens": [_resumo(r) for r in linhas]}


# -------------------------------------------------------------------- detalhe
@router.get("/contratos/detalhe")
def detalhe_contrato(id: Annotated[str, Query(min_length=10, max_length=60)]) -> dict:
    r = consultar_um(f"{BASE} WHERE numero_controle_pncp = %(id)s", {"id": id})
    if not r:
        raise HTTPException(404, "Contrato não encontrado")
    licitacao = None
    if r["numero_controle_compra"]:
        lic = consultar_um(
            "SELECT numero_controle_pncp, modalidade_nome, objeto, valor_estimado, valor_homologado, "
            "data_publicacao, situacao FROM vw_contratacao WHERE numero_controle_pncp = %(id)s",
            {"id": r["numero_controle_compra"]},
        )
        licitacao = {
            "id": r["numero_controle_compra"],
            "link_pncp": link_licitacao(r["numero_controle_compra"]),
            "carregada": bool(lic),
            "modalidade": lic.get("modalidade_nome"),
            "objeto": lic.get("objeto"),
            "valor_estimado": _num(lic.get("valor_estimado")),
            "valor_homologado": _num(lic.get("valor_homologado")),
            "data_publicacao": lic.get("data_publicacao"),
            "situacao": lic.get("situacao"),
        }
    return {
        **_resumo(r),
        "processo": r["processo"],
        "categoria_processo": r["categoria_processo"],
        "valor_inicial": _num(r["valor_inicial"]),
        "valor_acumulado": _num(r["valor_acumulado"]),
        "valor_parcela": _num(r["valor_parcela"]),
        "numero_parcelas": r["numero_parcelas"],
        "atualizado_pncp": r["atualizado_pncp"],
        "unidade": {"codigo": r["unidade_codigo"], "nome": r["unidade_nome"], "municipio": r["municipio_nome"], "uf": r["uf"]},
        "licitacao": licitacao,
    }


# ------------------------------------------------------- resumo do indicador
@router.get("/atipicos/resumo")
def resumo_atipicos(f: FiltrosDep) -> dict:
    where, p = f.where("data_publicacao")
    contagem = {
        r["indicador_nivel"]: r["n"]
        for r in consultar(f"SELECT indicador_nivel, count(*) AS n FROM vw_contrato_completo {where} GROUP BY 1", p)
    }
    where_s, p_s = f.where("data_publicacao", ["indicador_nivel IN ('acima', 'muito_acima')"])
    maiores = consultar(
        f"SELECT * FROM ({BASE} {where_s}) t ORDER BY {ORDENS[Ordem.razao_desc]} LIMIT 5", p_s
    )
    return {
        "contagem": {n: contagem.get(n, 0) for n in ("normal", "acima", "muito_acima", "sem_base", "nao_informado")},
        "maiores": [_resumo(r) for r in maiores],
    }


@router.get("/contratos/categorias")
def categorias() -> list[dict]:
    linhas = consultar("SELECT categoria, count(*) AS n FROM contrato_indicador GROUP BY 1 ORDER BY 2 DESC")
    return [{"codigo": r["categoria"], "nome": ROTULOS_CATEGORIA.get(r["categoria"], r["categoria"]), "qtd": r["n"]}
            for r in linhas]
