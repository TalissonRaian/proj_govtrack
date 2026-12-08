"""Cliente da API de Consulta do PNCP (https://pncp.gov.br/api/consulta)."""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Iterator

import httpx
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from . import config

log = logging.getLogger(__name__)


def formatar_data(d: date) -> str:
    """Converte uma data para o formato yyyyMMdd usado pela API."""
    return d.strftime("%Y%m%d")


def _erro_recuperavel(exc: BaseException) -> bool:
    if isinstance(exc, (httpx.TimeoutException, httpx.TransportError)):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        return status == 429 or status >= 500
    return False


@dataclass
class Estatisticas:
    requisicoes: int = 0
    erros: int = 0
    segundos: float = 0.0
    por_endpoint: dict[str, int] = field(default_factory=dict)


class PNCPClient:
    def __init__(
        self,
        base_url: str = config.BASE_URL,
        timeout: float = config.TIMEOUT_SEGUNDOS,
        pausa: float = config.PAUSA_ENTRE_REQUISICOES,
        max_tentativas: int = config.MAX_TENTATIVAS,
        espera_max: float = 60.0,
    ) -> None:
        self._http = httpx.Client(
            base_url=base_url,
            timeout=timeout,
            headers={"User-Agent": config.USER_AGENT, "Accept": "application/json"},
        )
        self.pausa = pausa
        self.stats = Estatisticas()
        self._lock = threading.Lock()  # permite uso em várias threads
        self._get = retry(
            retry=retry_if_exception(_erro_recuperavel),
            stop=stop_after_attempt(max_tentativas),
            wait=wait_exponential(multiplier=1, min=1 if espera_max else 0, max=espera_max),
            reraise=True,
            before_sleep=lambda rs: log.warning(
                "Tentativa %s falhou (%s); repetindo...", rs.attempt_number, rs.outcome.exception()
            ),
        )(self._get_uma_vez)

    # ------------------------------------------------------------------ HTTP
    def _get_uma_vez(self, path: str, params: dict[str, Any]) -> dict[str, Any] | None:
        params = {k: v for k, v in params.items() if v is not None}
        inicio = time.perf_counter()
        chave = path if not path.startswith("/v1/orgaos/") else "/v1/orgaos/{cnpj}/compras"
        with self._lock:
            self.stats.requisicoes += 1
            self.stats.por_endpoint[chave] = self.stats.por_endpoint.get(chave, 0) + 1
        try:
            resp = self._http.get(path, params=params)
            resp.raise_for_status()
            if resp.status_code == 204 or not resp.content:
                return None
            return resp.json()
        except Exception:
            with self._lock:
                self.stats.erros += 1
            raise
        finally:
            with self._lock:
                self.stats.segundos += time.perf_counter() - inicio
            if self.pausa:
                time.sleep(self.pausa)

    def _paginar(self, path: str, params: dict[str, Any], tamanho: int) -> Iterator[dict[str, Any]]:
        pagina = 1
        while True:
            corpo = self._get(path, {**params, "pagina": pagina, "tamanhoPagina": tamanho})
            if not corpo:
                return
            yield from corpo.get("data") or []
            total_paginas = corpo.get("totalPaginas") or 0
            restantes = corpo.get("paginasRestantes")
            if pagina >= total_paginas or restantes == 0:
                return
            pagina += 1

    def fechar(self) -> None:
        self._http.close()

    def __enter__(self) -> "PNCPClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.fechar()

    # -------------------------------------------------------------- Endpoints
    def contratacoes_publicacao(
        self,
        data_ini: date,
        data_fim: date,
        modalidade: int,
        uf: str | None = None,
        municipio_ibge: str | None = None,
        cnpj: str | None = None,
    ) -> Iterator[dict[str, Any]]:
        return self._paginar(
            "/v1/contratacoes/publicacao",
            {
                "dataInicial": formatar_data(data_ini),
                "dataFinal": formatar_data(data_fim),
                "codigoModalidadeContratacao": modalidade,
                "uf": uf,
                "codigoMunicipioIbge": municipio_ibge,
                "cnpj": cnpj,
            },
            config.TAM_PAGINA_CONTRATACOES,
        )

    def contratacoes_proposta(
        self,
        data_fim: date,
        uf: str | None = None,
        modalidade: int | None = None,
    ) -> Iterator[dict[str, Any]]:
        return self._paginar(
            "/v1/contratacoes/proposta",
            {
                "dataFinal": formatar_data(data_fim),
                "uf": uf,
                "codigoModalidadeContratacao": modalidade,
            },
            config.TAM_PAGINA_CONTRATACOES,
        )

    def contratos(
        self, data_ini: date, data_fim: date, cnpj_orgao: str | None = None
    ) -> Iterator[dict[str, Any]]:
        return self._paginar(
            "/v1/contratos",
            {
                "dataInicial": formatar_data(data_ini),
                "dataFinal": formatar_data(data_fim),
                "cnpjOrgao": cnpj_orgao,
            },
            config.TAM_PAGINA_CONTRATOS,
        )

    def contratos_atualizacao(
        self, data_ini: date, data_fim: date, cnpj_orgao: str | None = None
    ) -> Iterator[dict[str, Any]]:
        return self._paginar(
            "/v1/contratos/atualizacao",
            {
                "dataInicial": formatar_data(data_ini),
                "dataFinal": formatar_data(data_fim),
                "cnpjOrgao": cnpj_orgao,
            },
            config.TAM_PAGINA_CONTRATOS,
        )

    def contratacao(self, cnpj: str, ano: int, sequencial: int) -> dict[str, Any] | None:
        return self._get(f"/v1/orgaos/{cnpj}/compras/{ano}/{sequencial}", {})


def eh_da_uf(registro: dict[str, Any], uf: str) -> bool:
    """Indica se o registro (contrato/contratação) pertence a uma unidade da UF."""
    unidade = registro.get("unidadeOrgao") or {}
    return (unidade.get("ufSigla") or "").upper() == uf.upper()
