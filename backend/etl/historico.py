"""Coleta de histórico mês a mês, carregando cada mês nos bancos assim que termina.

Uso (a partir da pasta backend):
    python -m etl.historico --desde 2026-01 --ate 2026-10 --bancos .env .env.producao

- Vai do mês mais recente para o mais antigo, para o site ganhar os dados novos primeiro.
- Cada mês usa o checkpoint da coleta: se cair, basta rodar de novo.
- No fim, faz uma segunda passada só de contratos em todos os meses, para consultar os órgãos
  descobertos depois (o cadastro de órgãos cresce a cada mês coletado). Órgãos já consultados
  em um mês são pulados pelo checkpoint.
- Coleta e carga rodam como subprocessos, para cada banco usar o seu arquivo .env.
"""
from __future__ import annotations

import argparse
import logging
import os
import subprocess
import sys
import time
from datetime import date, timedelta
from pathlib import Path

DIR_BACKEND = Path(__file__).resolve().parents[1]
log = logging.getLogger("etl.historico")


def _meses(desde: str, ate: str) -> list[tuple[date, date]]:
    a, m = map(int, desde.split("-"))
    a_fim, m_fim = map(int, ate.split("-"))
    meses = []
    while (a, m) <= (a_fim, m_fim):
        inicio = date(a, m, 1)
        prox = date(a + (m == 12), m % 12 + 1, 1)
        meses.append((inicio, prox - timedelta(days=1)))
        a, m = prox.year, prox.month
    return list(reversed(meses))  # mais recente primeiro


def _rodar(args: list[str], env_file: str | None = None) -> bool:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    if env_file:
        env["GOVTRACK_ENV_FILE"] = env_file
    r = subprocess.run([sys.executable, "-m", *args], cwd=DIR_BACKEND, env=env)
    return r.returncode == 0


def _carregar(bancos: list[str]) -> None:
    for banco in bancos:
        ok = _rodar(["etl.carga"], banco)
        log.info("Carga em %s: %s", banco, "OK" if ok else "FALHOU")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Coleta de histórico mês a mês (Govtrack)")
    p.add_argument("--desde", required=True, help="AAAA-MM")
    p.add_argument("--ate", required=True, help="AAAA-MM")
    p.add_argument("--bancos", nargs="+", default=[".env"], help="arquivos .env dos bancos a carregar")
    p.add_argument("--sem-segunda-passada", action="store_true")
    args = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [historico] %(message)s")
    meses = _meses(args.desde, args.ate)
    t0 = time.perf_counter()
    log.info("Meses a coletar: %s", ", ".join(f"{i:%m/%Y}" for i, _ in meses))

    for n, (inicio, fim) in enumerate(meses, 1):
        log.info("=== [%d/%d] %s ===", n, len(meses), f"{inicio:%m/%Y}")
        ok = _rodar(["etl.coleta", "--inicio", inicio.isoformat(), "--fim", fim.isoformat(), "--sem-propostas"])
        log.info("Coleta %s: %s (%.0f min desde o início)", f"{inicio:%m/%Y}", "OK" if ok else "FALHOU",
                 (time.perf_counter() - t0) / 60)
        _carregar(args.bancos)

    if not args.sem_segunda_passada:
        log.info("=== Segunda passada: contratos de órgãos descobertos depois ===")
        for inicio, fim in meses:
            _rodar(["etl.coleta", "--inicio", inicio.isoformat(), "--fim", fim.isoformat(),
                    "--sem-contratacoes", "--sem-propostas"])
        _carregar(args.bancos)

    log.info("FIM do histórico em %.0f min", (time.perf_counter() - t0) / 60)


if __name__ == "__main__":
    main()
