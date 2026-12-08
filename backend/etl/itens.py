"""Coleta dos itens e resultados (preços unitários) das licitações de RO.

Usa a API "pncp" (https://pncp.gov.br/api/pncp), bem mais rápida que a de consulta:
  GET /v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens                       -> quantidade, unidade, preço estimado
  GET /v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens/{n}/resultados         -> fornecedor e preço unitário homologado

Uso (a partir da pasta backend):
    python -m etl.itens                     # licitações coletadas + as citadas pelos contratos
    python -m etl.itens --periodo 20261101-20261130
    python -m etl.itens --rebuscar-sem-resultado   # refaz licitações cujos itens ainda não tinham resultado

Saída: data/raw/itens/<cnpj>-<ano>-<seq>.json  ({"compra", "coletado_em", "itens", "resultados"})
O arquivo já existente funciona como checkpoint.
"""
from __future__ import annotations

import argparse
import glob
import json
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from . import config

log = logging.getLogger("etl.itens")
BASE_PNCP = "https://pncp.gov.br/api/pncp"
DIR_ITENS = config.DIR_RAW / "itens"
TAM_PAGINA = 500


def _recuperavel(exc: BaseException) -> bool:
    if isinstance(exc, (httpx.TimeoutException, httpx.TransportError)):
        return True
    return isinstance(exc, httpx.HTTPStatusError) and (exc.response.status_code == 429 or exc.response.status_code >= 500)


class ClienteItens:
    def __init__(self, pausa: float = 0.1) -> None:
        self._http = httpx.Client(base_url=BASE_PNCP, timeout=60, headers={"User-Agent": config.USER_AGENT})
        self.pausa = pausa
        self.requisicoes = 0
        self._lock = threading.Lock()

    @retry(retry=retry_if_exception(_recuperavel), stop=stop_after_attempt(5),
           wait=wait_exponential(min=1, max=30), reraise=True)
    def _get(self, caminho: str, params: dict | None = None) -> Any:
        with self._lock:
            self.requisicoes += 1
        try:
            r = self._http.get(caminho, params=params)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.json() if r.content else None
        finally:
            if self.pausa:
                time.sleep(self.pausa)

    def itens(self, cnpj: str, ano: int, seq: int) -> list[dict]:
        todos: list[dict] = []
        pagina = 1
        while True:
            lote = self._get(f"/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens",
                             {"pagina": pagina, "tamanhoPagina": TAM_PAGINA}) or []
            todos.extend(lote)
            if len(lote) < TAM_PAGINA:
                return todos
            pagina += 1

    def resultados(self, cnpj: str, ano: int, seq: int, numero_item: int) -> list[dict]:
        return self._get(f"/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens/{numero_item}/resultados") or []

    def fechar(self) -> None:
        self._http.close()


def compras_coletadas(periodo: str | None) -> list[dict]:
    """Licitações de data/raw/contratacoes (sem duplicar)."""
    padrao = f"{periodo}_mod*.jsonl" if periodo else "*.jsonl"
    vistas: dict[str, dict] = {}
    for arq in sorted(glob.glob(str(config.DIR_RAW / "contratacoes" / padrao))):
        for linha in open(arq, encoding="utf-8"):
            r = json.loads(linha)
            vistas[r["numeroControlePNCP"]] = {
                "id": r["numeroControlePNCP"],
                "cnpj": r["orgaoEntidade"]["cnpj"],
                "ano": r["anoCompra"],
                "seq": r["sequencialCompra"],
            }
    return list(vistas.values())


_ID_COMPRA = re.compile(r"^(\d{14})-1-(\d+)/(\d{4})$")


def compras_citadas_por_contratos() -> list[dict]:
    """Licitações de origem citadas pelos contratos de RO (podem ser de meses anteriores ou atas)."""
    vistas: dict[str, dict] = {}
    for arq in glob.glob(str(config.DIR_RAW / "contratos" / "*" / "*.jsonl")):
        for linha in open(arq, encoding="utf-8"):
            r = json.loads(linha)
            m = _ID_COMPRA.match(r.get("numeroControlePncpCompra") or "")
            if m:
                cnpj, seq, ano = m.groups()
                vistas[m.group(0)] = {"id": m.group(0), "cnpj": cnpj, "ano": int(ano), "seq": int(seq)}
    return list(vistas.values())


def arquivo(c: dict) -> Path:
    return DIR_ITENS / f"{c['cnpj']}-{c['ano']}-{c['seq']}.json"


def precisa_coletar(c: dict, rebuscar_sem_resultado: bool) -> bool:
    a = arquivo(c)
    if not a.exists():
        return True
    if not rebuscar_sem_resultado:
        return False
    dados = json.loads(a.read_text(encoding="utf-8"))
    return any(not i.get("temResultado") for i in dados["itens"])


def coletar_compra(cli: ClienteItens, c: dict) -> tuple[int, int]:
    itens = cli.itens(c["cnpj"], c["ano"], c["seq"])
    resultados: dict[str, list[dict]] = {}
    for i in itens:
        if i.get("temResultado"):
            resultados[str(i["numeroItem"])] = cli.resultados(c["cnpj"], c["ano"], c["seq"], i["numeroItem"])
    destino = arquivo(c)
    tmp = destino.with_suffix(".tmp")
    tmp.write_text(json.dumps({"compra": c["id"], "coletado_em": datetime.now().isoformat(timespec="seconds"),
                               "itens": itens, "resultados": resultados}, ensure_ascii=False), encoding="utf-8")
    tmp.replace(destino)
    return len(itens), len(resultados)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Coleta itens e resultados das licitações de RO")
    p.add_argument("--periodo", help="ex.: 20261101-20261130 (padrão: todas as licitações coletadas)")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--rebuscar-sem-resultado", action="store_true")
    args = p.parse_args(argv)

    config.DIR_DATA.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [itens] %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(config.DIR_DATA / "itens.log", encoding="utf-8")])
    logging.getLogger("httpx").setLevel(logging.WARNING)
    DIR_ITENS.mkdir(parents=True, exist_ok=True)

    compras = compras_coletadas(args.periodo)
    if not args.periodo:
        ids = {c["id"] for c in compras}
        citadas = [c for c in compras_citadas_por_contratos() if c["id"] not in ids]
        log.info("Licitações citadas por contratos e ainda fora da lista: %d", len(citadas))
        compras += citadas
    pendentes = [c for c in compras if precisa_coletar(c, args.rebuscar_sem_resultado)]
    log.info("Licitações: %d no total, %d a coletar", len(compras), len(pendentes))

    cli = ClienteItens()
    t0 = time.perf_counter()
    feitos = n_itens = n_res = erros = 0
    try:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futuros = {pool.submit(coletar_compra, cli, c): c for c in pendentes}
            for fut in as_completed(futuros):
                feitos += 1
                try:
                    a, b = fut.result()
                    n_itens += a
                    n_res += b
                except Exception as exc:  # uma licitação com erro não derruba a coleta
                    erros += 1
                    log.error("%s: falhou (%s)", futuros[fut]["id"], exc)
                if feitos % 50 == 0 or feitos == len(pendentes):
                    log.info("[%d/%d] itens: %d, com resultado: %d, erros: %d, requisições: %d, %.0f min",
                             feitos, len(pendentes), n_itens, n_res, erros, cli.requisicoes, (time.perf_counter() - t0) / 60)
    finally:
        cli.fechar()
    log.info("FIM: %d licitações, %d itens, %d com resultado, %d erros em %.0f min",
             feitos, n_itens, n_res, erros, (time.perf_counter() - t0) / 60)


if __name__ == "__main__":
    main()
