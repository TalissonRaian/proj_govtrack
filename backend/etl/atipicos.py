"""Indicador de valor atípico dos contratos (seção 5 do PROJETO.md).

Uso (a partir da pasta backend; respeita GOVTRACK_ENV_FILE):
    python -m etl.atipicos               # recalcula a tabela contrato_indicador
    python -m etl.atipicos --relatorio   # recalcula e mostra a calibração

Método
- Cada contrato recebe uma categoria (etl.categorias) e um tipo: "empenho" ou "contrato".
- Grupo de comparação: (categoria, tipo) se tiver >= MIN_GRUPO valores válidos; senão só a
  categoria; senão "sem base de comparação". A categoria "outros" nunca é comparada.
- Sobre log10(valor): mediana e MAD; z robusto = 0,6745 * (x - mediana) / MAD (se MAD = 0, usa
  IQR / 1,349). Razão = valor / mediana do grupo (em reais).
- Níveis: "muito_acima" (z > 5 e razão >= 20), "acima" (z > 3,5 e razão >= 5), "normal",
  "sem_base", "nao_informado" (valor nulo ou <= 0).
O indicador aponta valores fora do padrão do grupo. NÃO indica irregularidade.
"""
from __future__ import annotations

import argparse
import math
import statistics
from collections import defaultdict
from dataclasses import dataclass

from .categorias import OUTROS, ROTULOS, categorizar

MIN_GRUPO = 10
# Valores de contrato variam em ordens de grandeza (quantidade, duração), então além do z robusto
# exige-se uma distância mínima da mediana do grupo para sinalizar.
Z_ACIMA, RAZAO_ACIMA = 3.5, 5.0
Z_MUITO, RAZAO_MUITO = 5.0, 20.0

NIVEIS = ("normal", "acima", "muito_acima", "sem_base", "nao_informado")


@dataclass
class Entrada:
    id: str
    objeto: str | None
    tipo_contrato: str | None
    valor: float | None


@dataclass
class Resultado:
    id: str
    categoria: str
    grupo: str
    n_grupo: int | None
    mediana_grupo: float | None
    z_robusto: float | None
    razao_mediana: float | None
    nivel: str


def tipo_grupo(tipo_contrato: str | None) -> str:
    return "empenho" if "empenho" in (tipo_contrato or "").lower() else "contrato"


def _quartis(xs: list[float]) -> tuple[float, float]:
    q = statistics.quantiles(xs, n=4, method="inclusive")
    return q[0], q[2]


def _estatisticas(valores: list[float]) -> tuple[float, float, float]:
    """(mediana do log, escala robusta do log, mediana em reais)."""
    logs = [math.log10(v) for v in valores]
    med = statistics.median(logs)
    mad = statistics.median(abs(x - med) for x in logs)
    escala = mad / 0.6745 if mad > 0 else 0.0
    if escala == 0 and len(logs) >= 4:
        q1, q3 = _quartis(logs)
        escala = (q3 - q1) / 1.349
    return med, escala, statistics.median(valores)


def classificar(valor: float, med_log: float, escala: float, mediana: float) -> tuple[float, float, str]:
    razao = valor / mediana if mediana > 0 else math.inf
    x = math.log10(valor)
    if escala > 0:
        z = (x - med_log) / escala
    else:
        z = math.inf if x > med_log else 0.0
    if z > Z_MUITO and razao >= RAZAO_MUITO:
        nivel = "muito_acima"
    elif z > Z_ACIMA and razao >= RAZAO_ACIMA:
        nivel = "acima"
    else:
        nivel = "normal"
    return z, razao, nivel


def calcular(entradas: list[Entrada]) -> list[Resultado]:
    validos: dict[tuple[str, str], list[float]] = defaultdict(list)
    por_categoria: dict[str, list[float]] = defaultdict(list)
    info = []
    for e in entradas:
        cat = categorizar(e.objeto)
        tg = tipo_grupo(e.tipo_contrato)
        ok = e.valor is not None and e.valor > 0
        info.append((e, cat, tg, ok))
        if ok:
            validos[(cat, tg)].append(float(e.valor))
            por_categoria[cat].append(float(e.valor))

    cache: dict[str, tuple[float, float, float]] = {}

    def stats(chave: str, valores: list[float]):
        if chave not in cache:
            cache[chave] = _estatisticas(valores)
        return cache[chave]

    resultados = []
    for e, cat, tg, ok in info:
        if not ok:
            resultados.append(Resultado(e.id, cat, "", None, None, None, None, "nao_informado"))
            continue
        if cat == OUTROS:
            resultados.append(Resultado(e.id, cat, OUTROS, None, None, None, None, "sem_base"))
            continue
        if len(validos[(cat, tg)]) >= MIN_GRUPO:
            chave, valores = f"{cat}|{tg}", validos[(cat, tg)]
        elif len(por_categoria[cat]) >= MIN_GRUPO:
            chave, valores = cat, por_categoria[cat]
        else:
            resultados.append(Resultado(e.id, cat, cat, len(por_categoria[cat]), None, None, None, "sem_base"))
            continue
        med_log, escala, mediana = stats(chave, valores)
        z, razao, nivel = classificar(float(e.valor), med_log, escala, mediana)
        resultados.append(Resultado(
            e.id, cat, chave, len(valores), round(mediana, 2),
            None if math.isinf(z) else round(z, 3), None if math.isinf(razao) else round(razao, 3), nivel,
        ))
    return resultados


# ------------------------------------------------------------------- banco
def gravar(conn, resultados: list[Resultado]) -> None:
    with conn.cursor() as cur:
        cur.execute("DELETE FROM contrato_indicador")
        cur.executemany(
            """INSERT INTO contrato_indicador (numero_controle_pncp, categoria, grupo, n_grupo,
                   mediana_grupo, z_robusto, razao_mediana, nivel)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            [(r.id, r.categoria, r.grupo, r.n_grupo, r.mediana_grupo, r.z_robusto, r.razao_mediana, r.nivel)
             for r in resultados],
        )


def relatorio(resultados: list[Resultado], objetos: dict[str, tuple[str, float, str]]) -> None:
    from collections import Counter

    total = len(resultados)
    print(f"\nContratos: {total}")
    cats = Counter(r.categoria for r in resultados)
    print(f"Em 'outros': {cats[OUTROS]} ({cats[OUTROS] / total:.1%})")
    print("\nCategorias:")
    for c, n in cats.most_common():
        print(f"  {ROTULOS.get(c, c):<48} {n:>6}")
    niveis = Counter(r.nivel for r in resultados)
    print("\nNíveis:")
    for nv in NIVEIS:
        print(f"  {nv:<15} {niveis[nv]:>6} ({niveis[nv] / total:.1%})")
    print("\n20 maiores razões entre os sinalizados:")
    sinalizados = sorted((r for r in resultados if r.nivel in ("acima", "muito_acima")),
                         key=lambda r: r.razao_mediana or 0, reverse=True)[:20]
    for r in sinalizados:
        obj, valor, orgao = objetos[r.id]
        print(f"  {r.nivel:<11} {r.razao_mediana:>8.1f}x  R$ {valor:>15,.2f}  med R$ {r.mediana_grupo:>12,.2f}"
              f"  n={r.n_grupo:<4} {r.grupo:<32} | {orgao[:30]} | {(obj or '')[:70]}")


def main() -> None:
    from .db import conectar

    p = argparse.ArgumentParser(description="Recalcula o indicador de valor atípico")
    p.add_argument("--relatorio", action="store_true")
    args = p.parse_args()

    with conectar() as conn:
        linhas = conn.execute(
            "SELECT c.numero_controle_pncp, c.objeto, c.tipo_contrato, c.valor_global, o.razao_social "
            "FROM contrato c JOIN orgao o ON o.cnpj = c.orgao_cnpj"
        ).fetchall()
        entradas = [Entrada(l[0], l[1], l[2], float(l[3]) if l[3] is not None else None) for l in linhas]
        resultados = calcular(entradas)
        gravar(conn, resultados)
    print(f"Indicador recalculado para {len(resultados)} contratos.")
    if args.relatorio:
        relatorio(resultados, {l[0]: (l[1], float(l[3] or 0), l[4]) for l in linhas})


if __name__ == "__main__":
    main()
