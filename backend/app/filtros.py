"""Filtros comuns das rotas (query string) e montagem segura do WHERE."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Query


class Esfera(str, Enum):
    federal = "F"
    estadual = "E"
    municipal = "M"


@dataclass
class Filtros:
    inicio: date | None
    fim: date | None
    municipio: str | None
    orgao: str | None
    esfera: Esfera | None

    def where(self, coluna_data: str, extra: list[str] | None = None) -> tuple[str, dict[str, Any]]:
        """Monta 'WHERE ...' e os parâmetros. `coluna_data` vem do código, nunca do usuário."""
        cond: list[str] = list(extra or [])
        params: dict[str, Any] = {}
        if self.inicio:
            cond.append(f"{coluna_data} >= %(inicio)s")
            params["inicio"] = self.inicio
        if self.fim:
            cond.append(f"{coluna_data} < %(fim_exclusivo)s")
            params["fim_exclusivo"] = self.fim + timedelta(days=1)
        if self.municipio:
            cond.append("municipio_ibge = %(municipio)s")
            params["municipio"] = self.municipio
        if self.orgao:
            cond.append("orgao_cnpj = %(orgao)s")
            params["orgao"] = self.orgao
        if self.esfera:
            cond.append("esfera_id = %(esfera)s")
            params["esfera"] = self.esfera.value
        return ("WHERE " + " AND ".join(cond)) if cond else "", params


def obter_filtros(
    inicio: Annotated[date | None, Query(description="Data inicial (AAAA-MM-DD), pela data de publicação no PNCP")] = None,
    fim: Annotated[date | None, Query(description="Data final (AAAA-MM-DD), inclusiva")] = None,
    municipio: Annotated[str | None, Query(pattern=r"^\d{7}$", description="Código IBGE do município")] = None,
    orgao: Annotated[str | None, Query(pattern=r"^\d{14}$", description="CNPJ do órgão (só números)")] = None,
    esfera: Annotated[Esfera | None, Query(description="F = federal, E = estadual, M = municipal")] = None,
) -> Filtros:
    if inicio and fim and fim < inicio:
        raise HTTPException(422, "'fim' deve ser maior ou igual a 'inicio'")
    return Filtros(inicio, fim, municipio, orgao, esfera)


FiltrosDep = Annotated[Filtros, Depends(obter_filtros)]


def mascarar_ni(ni: str | None, tipo_pessoa: str | None) -> str | None:
    """LGPD: mascara CPF de fornecedor pessoa física (ex.: ***.456.789-**)."""
    if not ni:
        return ni
    if tipo_pessoa == "PF" or len(ni) == 11:
        return f"***.{ni[3:6]}.{ni[6:9]}-**" if len(ni) == 11 else "***"
    return ni
