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
    Ordem.razao_desc: "final_razao DESC NULLS LAST, valor_global DESC NULLS LAST, numero_controle_pncp",
}

BASE = f"SELECT *, {SQL_SITUACAO} AS situacao FROM vw_contrato_completo"


def _escapar_like(texto: str) -> str:
    return texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _num(v: Any) -> float | None:
    return float(v) if v is not None else None


def _indicador_valor(r: dict[str, Any]) -> dict[str, Any]:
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


def _indicador(r: dict[str, Any]) -> dict[str, Any]:
    """Indicador exibido: por preço unitário dos itens quando houver itens comparados; senão, por valor total."""
    return {
        **_indicador_valor(r),
        "base": r["final_base"],                # itens | valor
        "nivel": r["final_nivel"],
        "razao": _num(r.get("final_razao")),
        "valor_total": {"nivel": r["indicador_nivel"], "razao_mediana": _num(r.get("indicador_razao"))},
        "itens": {
            "n": r.get("itens_n") or 0,
            "comparados": r.get("itens_comparados") or 0,
            "acima": r.get("itens_acima") or 0,
            "nivel": r.get("itens_nivel"),
            "pior_razao": _num(r.get("itens_pior_razao")),
        },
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
            extra.append("final_nivel IN ('acima', 'muito_acima')")
        else:
            extra.append("final_nivel = %(nivel)s")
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
    itens = consultar(
        """SELECT i.numero_item, i.descricao, i.unidade, i.unidade_norm, i.material_servico,
                  r.quantidade, r.valor_unitario, r.valor_total, i.valor_unitario_estimado,
                  p.metodo, p.n_licitacoes, p.mediana_unitaria, p.razao_mediana, coalesce(p.nivel, 'sem_base') AS nivel
           FROM item_resultado r
           JOIN item_compra i USING (compra_id, numero_item)
           LEFT JOIN item_preco_indicador p USING (compra_id, numero_item, sequencial)
           WHERE r.compra_id = %(compra)s AND r.fornecedor_ni = %(forn)s
           ORDER BY p.razao_mediana DESC NULLS LAST, r.valor_total DESC NULLS LAST""",
        {"compra": r["numero_controle_compra"], "forn": r["fornecedor_ni"]},
    ) if r["numero_controle_compra"] and r["fornecedor_ni"] else []
    return {
        **_resumo(r),
        "itens": [
            {
                "numero": i["numero_item"], "descricao": i["descricao"], "unidade": i["unidade"],
                "material_servico": i["material_servico"], "quantidade": _num(i["quantidade"]),
                "valor_unitario": _num(i["valor_unitario"]), "valor_total": _num(i["valor_total"]),
                "valor_unitario_estimado": _num(i["valor_unitario_estimado"]),
                "comparacao": {
                    "nivel": i["nivel"], "metodo": i["metodo"], "n_licitacoes": i["n_licitacoes"],
                    "mediana_unitaria": _num(i["mediana_unitaria"]), "razao_mediana": _num(i["razao_mediana"]),
                },
            }
            for i in itens
        ],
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
        for r in consultar(f"SELECT final_nivel AS indicador_nivel, count(*) AS n FROM vw_contrato_completo {where} GROUP BY 1", p)
    }
    where_s, p_s = f.where("data_publicacao", ["final_nivel IN ('acima', 'muito_acima')"])
    maiores = consultar(
        f"SELECT * FROM ({BASE} {where_s}) t ORDER BY {ORDENS[Ordem.razao_desc]} LIMIT 5", p_s
    )
    bases = {
        r["final_base"]: r["n"]
        for r in consultar(f"SELECT final_base, count(*) AS n FROM vw_contrato_completo {where} GROUP BY 1", p)
    }
    return {
        "contagem": {n: contagem.get(n, 0) for n in ("normal", "acima", "muito_acima", "sem_base", "nao_informado")},
        "por_base": {"itens": bases.get("itens", 0), "valor": bases.get("valor", 0)},
        "maiores": [_resumo(r) for r in maiores],
    }


@router.get("/contratos/categorias")
def categorias() -> list[dict]:
    linhas = consultar("SELECT categoria, count(*) AS n FROM contrato_indicador GROUP BY 1 ORDER BY 2 DESC")
    return [{"codigo": r["categoria"], "nome": ROTULOS_CATEGORIA.get(r["categoria"], r["categoria"]), "qtd": r["n"]}
            for r in linhas]


# ---------------------------------------------------------------- fornecedores
@router.get("/fornecedores/busca", tags=["fornecedores"])
def buscar_fornecedores(q: Annotated[str, Query(min_length=3, max_length=80, description="Nome ou CNPJ (com ou sem pontuação)")]) -> list[dict]:
    """Sugestões de fornecedores. CNPJ é buscado pelo prefixo; pessoa física só pelo nome (LGPD)."""
    digitos = re.sub(r"\D", "", q)
    so_numero = len(digitos) >= 8 and not re.sub(r"[\d\s./-]", "", q)
    if so_numero:
        cond, params = "f.tipo_pessoa IS DISTINCT FROM 'PF' AND length(f.ni) = 14 AND f.ni LIKE %(pref)s", {"pref": digitos + "%"}
    else:
        cond, params = "unaccent(lower(f.nome)) LIKE unaccent(lower(%(q)s))", {"q": f"%{_escapar_like(q.strip())}%"}
    linhas = consultar(
        f"""SELECT f.ni, f.nome, f.tipo_pessoa, count(c.*) AS qtd, sum(c.valor_global) AS valor
            FROM fornecedor f JOIN contrato c ON c.fornecedor_ni = f.ni
            WHERE {cond}
            GROUP BY f.ni, f.nome, f.tipo_pessoa
            ORDER BY valor DESC NULLS LAST LIMIT 10""",
        params,
    )
    return [{"ni": mascarar_ni(r["ni"], r["tipo_pessoa"]), "nome": r["nome"], "tipo_pessoa": r["tipo_pessoa"],
             "filtravel": r["tipo_pessoa"] != "PF" and len(r["ni"] or "") == 14,
             "qtd": r["qtd"], "valor": _num(r["valor"])} for r in linhas]


@router.get("/fornecedores/resumo", tags=["fornecedores"])
def resumo_fornecedor(f: FiltrosDep, ni: Annotated[str, Query(pattern=r"^\d{14}$", description="CNPJ do fornecedor")]) -> dict:
    """Resumo dos contratos de um fornecedor (pessoa jurídica) com os filtros comuns aplicados."""
    forn = consultar_um("SELECT ni, nome, tipo_pessoa FROM fornecedor WHERE ni = %(ni)s", {"ni": ni})
    if not forn or forn["tipo_pessoa"] == "PF":
        raise HTTPException(404, "Fornecedor não encontrado")
    where, p = f.where("data_publicacao", ["fornecedor_ni = %(ni)s"])
    p["ni"] = ni
    tot = consultar_um(
        f"""SELECT count(*) AS qtd, sum(valor_global) AS valor, count(DISTINCT orgao_cnpj) AS orgaos,
                   count(DISTINCT municipio_ibge) AS municipios, min(data_publicacao)::date AS inicio,
                   max(data_publicacao)::date AS fim,
                   count(*) FILTER (WHERE final_nivel IN ('acima', 'muito_acima')) AS fora_padrao
            FROM vw_contrato_completo {where}""",
        p,
    )
    orgaos = consultar(
        f"""SELECT orgao_cnpj AS cnpj, orgao_nome AS nome, count(*) AS qtd, sum(valor_global) AS valor
            FROM vw_contrato_completo {where}
            GROUP BY 1, 2 ORDER BY valor DESC NULLS LAST LIMIT 5""",
        p,
    )
    return {
        "ni": forn["ni"], "nome": forn["nome"], "tipo_pessoa": forn["tipo_pessoa"],
        "qtd": tot["qtd"], "valor": _num(tot["valor"]), "orgaos": tot["orgaos"], "municipios": tot["municipios"],
        "inicio": tot["inicio"], "fim": tot["fim"], "fora_padrao": tot["fora_padrao"],
        "principais_orgaos": [{**o, "valor": _num(o["valor"])} for o in orgaos],
    }
