"""Coleta dos dados do PNCP somente de Rondônia.

Uso (a partir da pasta backend):
    python -m etl.coleta --inicio 2026-11-01 --fim 2026-11-30

Como o endpoint /v1/contratos não filtra por UF, a coleta é feita em 3 etapas:
  1. Contratações (licitações) de RO no período, por modalidade  -> usa o filtro uf=RO
  2. Licitações de RO com propostas abertas                      -> usa o filtro uf=RO
  3. Cadastro de órgãos de RO (CNPJs descobertos nas etapas 1 e 2,
     acumulado entre execuções) e contratos de cada órgão          -> /v1/contratos?cnpjOrgao=

Saída em data/raw/:
    contratacoes/<periodo>_modNN.jsonl
    contratacoes/_stats.json                checkpoint das contratações
    propostas_abertas_RO.jsonl
    orgaos_RO.json                          cadastro de órgãos de RO
    contratos/<periodo>/<cnpj>.jsonl        contratos de RO por órgão
    contratos/<periodo>/_stats.json         checkpoint e métricas por órgão
"""
from __future__ import annotations

import argparse
import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable

from . import config
from .pncp_client import PNCPClient, eh_da_uf

log = logging.getLogger("etl.coleta")


# ------------------------------------------------------------------ utilidades
def _ler_json(caminho: Path) -> dict[str, Any]:
    if caminho.exists():
        return json.loads(caminho.read_text(encoding="utf-8"))
    return {}


def _gravar_json(caminho: Path, dados: dict[str, Any]) -> None:
    tmp = caminho.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(caminho)


def _gravar_jsonl(caminho: Path, registros: Iterable[dict[str, Any]]) -> int:
    tmp = caminho.with_suffix(".tmp")
    n = 0
    with tmp.open("w", encoding="utf-8") as f:
        for r in registros:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
    tmp.replace(caminho)
    return n


def _ler_jsonl(caminho: Path) -> Iterable[dict[str, Any]]:
    with caminho.open(encoding="utf-8") as f:
        for linha in f:
            if linha.strip():
                yield json.loads(linha)


def _periodo(inicio: date, fim: date) -> str:
    return f"{inicio:%Y%m%d}-{fim:%Y%m%d}"


# ------------------------------------------------------------ 1. contratações
def coletar_contratacoes(cli: PNCPClient, inicio: date, fim: date, uf: str, refazer: bool) -> None:
    pasta = config.DIR_RAW / "contratacoes"
    pasta.mkdir(parents=True, exist_ok=True)
    arq_stats = pasta / "_stats.json"
    stats = _ler_json(arq_stats)
    periodo = _periodo(inicio, fim)

    for cod, nome in config.MODALIDADES.items():
        chave = f"{periodo}|{cod}"
        if chave in stats and not refazer:
            log.info("Contratações mod %d (%s): já coletado, pulando", cod, nome)
            continue
        req_antes = cli.stats.requisicoes
        n = _gravar_jsonl(
            pasta / f"{periodo}_mod{cod:02d}.jsonl",
            cli.contratacoes_publicacao(inicio, fim, cod, uf=uf),
        )
        stats[chave] = {
            "modalidade": cod,
            "modalidade_nome": nome,
            "total_uf": n,
            "requisicoes": cli.stats.requisicoes - req_antes,
            "coletado_em": datetime.now().isoformat(timespec="seconds"),
        }
        _gravar_json(arq_stats, stats)
        log.info("Contratações mod %d (%s): %d em %s", cod, nome, n, uf)


# --------------------------------------------------------- 2. propostas abertas
def coletar_propostas_abertas(cli: PNCPClient, uf: str, dias_a_frente: int = 60) -> None:
    data_fim = date.today() + timedelta(days=dias_a_frente)
    n = _gravar_jsonl(
        config.DIR_RAW / f"propostas_abertas_{uf}.jsonl",
        cli.contratacoes_proposta(data_fim, uf=uf),
    )
    log.info("Licitações com propostas abertas em %s (até %s): %d", uf, data_fim, n)


# ----------------------------------------------------- 3a. cadastro de órgãos
def atualizar_cadastro_orgaos(uf: str) -> dict[str, Any]:
    """Acumula em orgaos_<UF>.json os órgãos vistos em contratações/propostas/contratos da UF."""
    arq = config.DIR_RAW / f"orgaos_{uf}.json"
    cadastro = _ler_json(arq)
    fontes = list((config.DIR_RAW / "contratacoes").glob("*.jsonl"))
    fontes.append(config.DIR_RAW / f"propostas_abertas_{uf}.jsonl")
    fontes += list((config.DIR_RAW / "contratos").glob("*/*.jsonl"))

    novos = 0
    hoje = date.today().isoformat()
    for arq_fonte in fontes:
        if not arq_fonte.exists():
            continue
        for r in _ler_jsonl(arq_fonte):
            if not eh_da_uf(r, uf):
                continue
            org = r.get("orgaoEntidade") or {}
            cnpj = org.get("cnpj")
            if not cnpj:
                continue
            if cnpj not in cadastro:
                novos += 1
                cadastro[cnpj] = {
                    "razaoSocial": org.get("razaoSocial"),
                    "esferaId": org.get("esferaId"),
                    "poderId": org.get("poderId"),
                    "municipios": [],
                    "primeira_vez": hoje,
                }
            mun = (r.get("unidadeOrgao") or {}).get("municipioNome")
            if mun and mun not in cadastro[cnpj]["municipios"]:
                cadastro[cnpj]["municipios"].append(mun)
            cadastro[cnpj]["ultima_vez"] = hoje

    _gravar_json(arq, cadastro)
    log.info("Cadastro de órgãos de %s: %d órgãos (%d novos)", uf, len(cadastro), novos)
    return cadastro


# -------------------------------------------------- 3b. contratos por órgão
def coletar_contratos(
    cli: PNCPClient, inicio: date, fim: date, uf: str, cnpjs: list[str], refazer: bool, workers: int
) -> None:
    pasta = config.DIR_RAW / "contratos" / _periodo(inicio, fim)
    pasta.mkdir(parents=True, exist_ok=True)
    arq_stats = pasta / "_stats.json"
    stats = _ler_json(arq_stats)
    lock = threading.Lock()

    pendentes = [c for c in cnpjs if refazer or c not in stats]
    log.info("Contratos: %d órgãos a consultar (%d já no checkpoint)", len(pendentes), len(cnpjs) - len(pendentes))

    def tarefa(cnpj: str) -> tuple[str, dict[str, Any]]:
        t0 = time.perf_counter()
        total = 0
        da_uf: list[dict[str, Any]] = []
        for c in cli.contratos(inicio, fim, cnpj_orgao=cnpj):
            total += 1
            if eh_da_uf(c, uf):
                da_uf.append(c)
        _gravar_jsonl(pasta / f"{cnpj}.jsonl", da_uf)
        return cnpj, {
            "total_orgao": total,
            "total_uf": len(da_uf),
            "segundos": round(time.perf_counter() - t0, 2),
            "coletado_em": datetime.now().isoformat(timespec="seconds"),
        }

    feitos = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futuros = {pool.submit(tarefa, c): c for c in pendentes}
        for fut in as_completed(futuros):
            cnpj = futuros[fut]
            feitos += 1
            try:
                _, info = fut.result()
            except Exception as exc:  # um órgão com erro não derruba a coleta
                log.error("Contratos %s: falhou (%s); será tentado na próxima execução", cnpj, exc)
                continue
            with lock:
                stats[cnpj] = info
                _gravar_json(arq_stats, stats)
            log.info(
                "[%d/%d] Contratos %s: %d (%d em %s) em %.0fs",
                feitos, len(pendentes), cnpj, info["total_orgao"], info["total_uf"], uf, info["segundos"],
            )


# ------------------------------------------------------------------------ CLI
def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Coleta do PNCP para Rondônia (Govtrack)")
    p.add_argument("--inicio", type=date.fromisoformat, required=True, help="AAAA-MM-DD")
    p.add_argument("--fim", type=date.fromisoformat, required=True, help="AAAA-MM-DD")
    p.add_argument("--uf", default=config.UF)
    p.add_argument("--workers", type=int, default=3, help="requisições simultâneas na etapa de contratos")
    p.add_argument("--sem-contratacoes", action="store_true")
    p.add_argument("--sem-propostas", action="store_true")
    p.add_argument("--sem-contratos", action="store_true")
    p.add_argument("--refazer", action="store_true", help="ignora o checkpoint")
    args = p.parse_args(argv)

    if args.fim < args.inicio:
        p.error("--fim deve ser maior ou igual a --inicio")

    config.DIR_RAW.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(config.DIR_DATA / "coleta.log", encoding="utf-8"),
        ],
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)

    t0 = time.perf_counter()
    with PNCPClient() as cli:
        try:
            if not args.sem_contratacoes:
                coletar_contratacoes(cli, args.inicio, args.fim, args.uf, args.refazer)
            if not args.sem_propostas:
                coletar_propostas_abertas(cli, args.uf)
            cadastro = atualizar_cadastro_orgaos(args.uf)
            if not args.sem_contratos:
                coletar_contratos(
                    cli, args.inicio, args.fim, args.uf, sorted(cadastro), args.refazer, args.workers
                )
                atualizar_cadastro_orgaos(args.uf)
        finally:
            log.info(
                "Fim: %d requisições, %d erros, %.1fs na API, %.1fs no total. Por endpoint: %s",
                cli.stats.requisicoes, cli.stats.erros, cli.stats.segundos,
                time.perf_counter() - t0, cli.stats.por_endpoint,
            )


if __name__ == "__main__":
    main()
