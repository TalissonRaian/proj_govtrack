"""Normalização de unidades de medida dos itens (UND, UNIDADE, UNID -> unidade; QUILO, KG -> kg...).

Preços unitários só são comparáveis na mesma unidade. Unidades com tamanho de embalagem
("Embalagem 500 FL", "PACOTE 5KG") são mantidas como texto normalizado, porque o preço depende do tamanho.
"""
from __future__ import annotations

import re

from .categorias import normalizar

_SINONIMOS: dict[str, tuple[str, ...]] = {
    "unidade": ("und", "unid", "unidade", "unidades", "un", "uni", "und.", "unid.", "u", "ud", "unit", "unitario"),
    "kg": ("kg", "kgs", "quilo", "quilos", "quilograma", "quilogramas", "kilo", "kilos"),
    "g": ("g", "gr", "grama", "gramas"),
    "litro": ("l", "lt", "lts", "litro", "litros"),
    "ml": ("ml", "mililitro", "mililitros"),
    "metro": ("m", "mt", "mts", "metro", "metros", "ml linear", "metro linear"),
    "m2": ("m2", "m²", "metro quadrado", "metros quadrados"),
    "m3": ("m3", "m³", "metro cubico", "metros cubicos"),
    "caixa": ("cx", "cxa", "caixa", "caixas"),
    "pacote": ("pct", "pc", "pac", "pacote", "pacotes"),
    "fardo": ("fd", "fardo", "fardos"),
    "kit": ("kit", "kits"),
    "par": ("par", "pares"),
    "rolo": ("rl", "rolo", "rolos"),
    "galao": ("gl", "gal", "galao", "galoes"),
    "frasco": ("fr", "fco", "frasco", "frascos"),
    "ampola": ("amp", "ampola", "ampolas"),
    "comprimido": ("comp", "cp", "cpr", "comprimido", "comprimidos"),
    "capsula": ("cap", "caps", "capsula", "capsulas"),
    "tubo": ("tb", "tubo", "tubos"),
    "saco": ("sc", "saco", "sacos"),
    "lata": ("lt.", "lata", "latas"),
    "duzia": ("dz", "duzia", "duzias"),
    "resma": ("rm", "resma", "resmas"),
    "peca": ("pç", "pc.", "peca", "pecas"),
    "mes": ("mes", "meses", "mensal", "mensalidade"),
    "hora": ("h", "hr", "hrs", "hora", "horas"),
    "dia": ("dia", "dias", "diaria", "diarias"),
    "km": ("km", "quilometro", "quilometros", "km rodado"),
    "servico": ("serv", "servico", "servicos", "sv", "svc", "sv?", "srv"),
    "ano": ("ano", "anual", "anos"),
    "evento": ("evento", "eventos"),
    "pessoa": ("pessoa", "pessoas", "participante", "inscricao", "inscricoes", "vaga", "vagas"),
}
_MAPA = {s: canon for canon, sins in _SINONIMOS.items() for s in sins}


def normalizar_unidade(unidade: str | None) -> str:
    t = normalizar(unidade).strip(" .-")
    t = re.sub(r"[^\w\s²³?.]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    if not t:
        return "nao_informada"
    if t in _MAPA:
        return _MAPA[t]
    sem_ponto = t.replace(".", "")
    if sem_ponto in _MAPA:
        return _MAPA[sem_ponto]
    return t  # embalagens com tamanho e unidades raras ficam como texto normalizado
