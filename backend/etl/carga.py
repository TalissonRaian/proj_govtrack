"""Carga dos arquivos JSONL de data/raw no PostgreSQL.

Uso (a partir da pasta backend):
    python -m etl.carga

É idempotente: usa UPSERT (ON CONFLICT ... DO UPDATE), então pode ser executada
quantas vezes for preciso, sempre depois de uma nova coleta.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Iterable

from psycopg.types.json import Jsonb

from . import config
from .db import conectar
from .pncp_client import eh_da_uf

log = logging.getLogger("etl.carga")


# ------------------------------------------------------------- mapeamentos
def _nome(obj: Any) -> str | None:
    return obj.get("nome") if isinstance(obj, dict) else obj


def linha_orgao(r: dict) -> tuple:
    o = r["orgaoEntidade"]
    return (o["cnpj"], o.get("razaoSocial") or o["cnpj"], o.get("esferaId"), o.get("poderId"))


def linha_unidade(r: dict) -> tuple:
    u = r["unidadeOrgao"]
    return (
        r["orgaoEntidade"]["cnpj"], u["codigoUnidade"], u.get("nomeUnidade"),
        u.get("codigoIbge"), u.get("municipioNome"), u.get("ufSigla"),
    )


def linha_fornecedor(r: dict) -> tuple | None:
    if not r.get("niFornecedor"):
        return None
    return (r["niFornecedor"], r.get("nomeRazaoSocialFornecedor"), r.get("tipoPessoa"))


def linha_contratacao(r: dict) -> tuple:
    return (
        r["numeroControlePNCP"], r["orgaoEntidade"]["cnpj"], r["unidadeOrgao"]["codigoUnidade"],
        r.get("anoCompra"), r.get("sequencialCompra"), r.get("numeroCompra"), r.get("processo"),
        r.get("modalidadeId"), r.get("modoDisputaNome"), _nome(r.get("amparoLegal")),
        r.get("objetoCompra"), r.get("valorTotalEstimado"), r.get("valorTotalHomologado"),
        r.get("srp"), r.get("situacaoCompraNome"), r.get("dataPublicacaoPncp"),
        r.get("dataAberturaProposta"), r.get("dataEncerramentoProposta"),
        r.get("linkSistemaOrigem"), r.get("dataAtualizacaoGlobal") or r.get("dataAtualizacao"),
    )


def linha_contrato(r: dict) -> tuple:
    return (
        r["numeroControlePNCP"], r.get("numeroControlePncpCompra"), r["orgaoEntidade"]["cnpj"],
        r["unidadeOrgao"]["codigoUnidade"], r.get("niFornecedor"), r.get("numeroContratoEmpenho"),
        r.get("processo"), _nome(r.get("tipoContrato")), _nome(r.get("categoriaProcesso")),
        r.get("objetoContrato"), r.get("valorInicial"), r.get("valorGlobal"),
        r.get("valorAcumulado"), r.get("valorParcela"), r.get("numeroParcelas"),
        r.get("dataAssinatura"), r.get("dataVigenciaInicio"), r.get("dataVigenciaFim"),
        r.get("dataPublicacaoPncp"), r.get("dataAtualizacaoGlobal") or r.get("dataAtualizacao"),
    )


# ---------------------------------------------------------------------- SQL
SQL_RAW = """
INSERT INTO raw.{tabela} (numero_controle_pncp, payload, arquivo_origem) VALUES (%s, %s, %s)
ON CONFLICT (numero_controle_pncp) DO UPDATE
SET payload = EXCLUDED.payload, arquivo_origem = EXCLUDED.arquivo_origem, carregado_em = now()
"""

SQL_ORGAO = """
INSERT INTO orgao (cnpj, razao_social, esfera_id, poder_id) VALUES (%s, %s, %s, %s)
ON CONFLICT (cnpj) DO UPDATE SET razao_social = EXCLUDED.razao_social,
    esfera_id = EXCLUDED.esfera_id, poder_id = EXCLUDED.poder_id, atualizado_em = now()
"""

SQL_UNIDADE = """
INSERT INTO unidade (orgao_cnpj, codigo, nome, municipio_ibge, municipio_nome, uf)
VALUES (%s, %s, %s, %s, %s, %s)
ON CONFLICT (orgao_cnpj, codigo) DO UPDATE SET nome = EXCLUDED.nome,
    municipio_ibge = EXCLUDED.municipio_ibge, municipio_nome = EXCLUDED.municipio_nome, uf = EXCLUDED.uf
"""

SQL_FORNECEDOR = """
INSERT INTO fornecedor (ni, nome, tipo_pessoa) VALUES (%s, %s, %s)
ON CONFLICT (ni) DO UPDATE SET nome = EXCLUDED.nome, tipo_pessoa = EXCLUDED.tipo_pessoa
"""

SQL_CONTRATACAO = """
INSERT INTO contratacao (numero_controle_pncp, orgao_cnpj, unidade_codigo, ano, sequencial,
    numero_compra, processo, modalidade_id, modo_disputa, amparo_legal, objeto, valor_estimado,
    valor_homologado, srp, situacao, data_publicacao, data_abertura, data_encerramento,
    link_origem, atualizado_pncp)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
    %s::timestamp, %s::timestamp, %s::timestamp, %s, %s::timestamp)
ON CONFLICT (numero_controle_pncp) DO UPDATE SET
    orgao_cnpj = EXCLUDED.orgao_cnpj, unidade_codigo = EXCLUDED.unidade_codigo,
    modalidade_id = EXCLUDED.modalidade_id, modo_disputa = EXCLUDED.modo_disputa,
    amparo_legal = EXCLUDED.amparo_legal, objeto = EXCLUDED.objeto,
    valor_estimado = EXCLUDED.valor_estimado, valor_homologado = EXCLUDED.valor_homologado,
    srp = EXCLUDED.srp, situacao = EXCLUDED.situacao, data_publicacao = EXCLUDED.data_publicacao,
    data_abertura = EXCLUDED.data_abertura, data_encerramento = EXCLUDED.data_encerramento,
    link_origem = EXCLUDED.link_origem, atualizado_pncp = EXCLUDED.atualizado_pncp
"""

SQL_CONTRATO = """
INSERT INTO contrato (numero_controle_pncp, numero_controle_compra, orgao_cnpj, unidade_codigo,
    fornecedor_ni, numero_contrato, processo, tipo_contrato, categoria_processo, objeto,
    valor_inicial, valor_global, valor_acumulado, valor_parcela, numero_parcelas,
    data_assinatura, vigencia_inicio, vigencia_fim, data_publicacao, atualizado_pncp)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
    %s::date, %s::date, %s::date, %s::timestamp, %s::timestamp)
ON CONFLICT (numero_controle_pncp) DO UPDATE SET
    numero_controle_compra = EXCLUDED.numero_controle_compra, orgao_cnpj = EXCLUDED.orgao_cnpj,
    unidade_codigo = EXCLUDED.unidade_codigo, fornecedor_ni = EXCLUDED.fornecedor_ni,
    numero_contrato = EXCLUDED.numero_contrato, processo = EXCLUDED.processo,
    tipo_contrato = EXCLUDED.tipo_contrato, categoria_processo = EXCLUDED.categoria_processo,
    objeto = EXCLUDED.objeto, valor_inicial = EXCLUDED.valor_inicial,
    valor_global = EXCLUDED.valor_global, valor_acumulado = EXCLUDED.valor_acumulado,
    valor_parcela = EXCLUDED.valor_parcela, numero_parcelas = EXCLUDED.numero_parcelas,
    data_assinatura = EXCLUDED.data_assinatura, vigencia_inicio = EXCLUDED.vigencia_inicio,
    vigencia_fim = EXCLUDED.vigencia_fim, data_publicacao = EXCLUDED.data_publicacao,
    atualizado_pncp = EXCLUDED.atualizado_pncp
"""


# -------------------------------------------------------------------- carga
def _ler(arquivos: Iterable[Path]) -> list[tuple[dict, str]]:
    """Lê os JSONL e remove duplicados (fica o último visto)."""
    por_id: dict[str, tuple[dict, str]] = {}
    for arq in arquivos:
        with arq.open(encoding="utf-8") as f:
            for linha in f:
                if linha.strip():
                    r = json.loads(linha)
                    por_id[r["numeroControlePNCP"]] = (r, arq.relative_to(config.DIR_RAW).as_posix())
    return list(por_id.values())


def _dimensoes(cur, registros: list[dict], com_fornecedor: bool) -> None:
    cur.executemany(SQL_ORGAO, list({linha_orgao(r)[0]: linha_orgao(r) for r in registros}.values()))
    cur.executemany(SQL_UNIDADE, list({linha_unidade(r)[:2]: linha_unidade(r) for r in registros}.values()))
    if com_fornecedor:
        forn = {f[0]: f for f in (linha_fornecedor(r) for r in registros) if f}
        cur.executemany(SQL_FORNECEDOR, list(forn.values()))


def carregar(uf: str = config.UF) -> dict[str, int]:
    raw = config.DIR_RAW
    arq_propostas = raw / f"propostas_abertas_{uf}.jsonl"
    contratacoes = _ler(sorted((raw / "contratacoes").glob("*.jsonl")) + ([arq_propostas] if arq_propostas.exists() else []))
    contratos = _ler(sorted((raw / "contratos").glob("*/*.jsonl")))
    abertas = {r["numeroControlePNCP"] for r, _ in _ler([arq_propostas])} if arq_propostas.exists() else set()

    contratacoes = [(r, a) for r, a in contratacoes if eh_da_uf(r, uf)]
    contratos = [(r, a) for r, a in contratos if eh_da_uf(r, uf)]

    with conectar() as conn, conn.cursor() as cur:
        exec_id = cur.execute("INSERT INTO etl_execucao (etapa) VALUES ('carga') RETURNING id").fetchone()[0]

        cur.executemany(SQL_RAW.format(tabela="contratacao"),
                        [(r["numeroControlePNCP"], Jsonb(r), a) for r, a in contratacoes])
        cur.executemany(SQL_RAW.format(tabela="contrato"),
                        [(r["numeroControlePNCP"], Jsonb(r), a) for r, a in contratos])

        regs_ct = [r for r, _ in contratacoes]
        regs_c = [r for r, _ in contratos]
        _dimensoes(cur, regs_ct + regs_c, com_fornecedor=False)
        _dimensoes(cur, regs_c, com_fornecedor=True)

        cur.executemany(SQL_CONTRATACAO, [linha_contratacao(r) for r in regs_ct])
        cur.executemany(SQL_CONTRATO, [linha_contrato(r) for r in regs_c])

        # Marca as licitações com propostas abertas segundo a coleta mais recente
        cur.execute("UPDATE contratacao SET proposta_aberta = (numero_controle_pncp = ANY(%s))", (list(abertas),))

        resumo = {"contratacoes": len(regs_ct), "contratos": len(regs_c), "propostas_abertas": len(abertas)}
        cur.execute(
            "UPDATE etl_execucao SET finalizado_em = now(), registros = %s, detalhes = %s WHERE id = %s",
            (len(regs_ct) + len(regs_c), Jsonb(resumo), exec_id),
        )
    return resumo


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    resumo = carregar()
    log.info("Carga concluída: %s", resumo)


if __name__ == "__main__":
    main()
