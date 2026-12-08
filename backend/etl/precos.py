"""Indicador de preço unitário fora do padrão, por item (considera a quantidade).

Uso (a partir da pasta backend; respeita GOVTRACK_ENV_FILE):
    python -m etl.precos               # recalcula item_preco_indicador e contrato_indicador_itens
    python -m etl.precos --relatorio   # recalcula e mostra a calibração

Método
1. Observações: resultados homologados com preço unitário > 0 (item_resultado + item_compra).
2. Itens equivalentes ("vizinhos") de uma observação, SEMPRE na mesma unidade normalizada e do mesmo
   tipo (material/serviço), vindos de OUTRAS licitações:
   - mesmo código de catálogo (CATMAT/CATSER), quando o item tem código; senão
   - descrição parecida: similaridade de cosseno >= SIMILARIDADE_MIN entre vetores TF-IDF de
     n-gramas de caracteres da descrição normalizada.
3. Um preço por licitação vizinha (mediana dentro da licitação), para uma licitação grande não pesar mais.
   É preciso haver pelo menos MIN_LICITACOES licitações vizinhas; senão, "sem_base".
4. Sobre log10(preço unitário): mediana e MAD dos vizinhos; z robusto e razão = preço / mediana.
   "muito_acima": z > Z_MUITO e razão >= RAZAO_MUITO; "acima": z > Z_ACIMA e razão >= RAZAO_ACIMA.
5. Contrato: itens cujo resultado é do mesmo fornecedor do contrato, na licitação de origem do contrato.
   O nível do contrato é o pior nível entre esses itens.
O indicador aponta preços unitários fora do padrão de itens semelhantes. NÃO indica irregularidade.
"""
from __future__ import annotations

import argparse
import math
import statistics
from collections import defaultdict
from dataclasses import dataclass

from .categorias import normalizar

SIMILARIDADE_MIN = 0.65
MIN_LICITACOES = 5
MIN_PALAVRAS = 3              # descrição curta + unidade de contagem genérica = item genérico ("Seringa", "Suporte")
UNIDADES_CONTAGEM = {"unidade", "peca", "kit", "caixa", "pacote", "conjunto", "jogo", "nao_informada"}
MAX_DISPERSAO_LOG = 1.0       # Q3/Q1 dos vizinhos > 10x => grupo heterogêneo, sem base confiável
# Serviços só são comparáveis quando a unidade mede algo de forma objetiva; "unidade", "serviço",
# "evento" etc. variam de um lanche a um evento inteiro.
UNIDADES_MENSURAVEIS_SERVICO = {"km", "hora", "mes", "dia", "m2", "m3", "metro", "kg", "litro", "ano"}
_PARADAS = {"de", "da", "do", "das", "dos", "para", "com", "sem", "tipo", "em", "e", "ou", "a", "o", "no", "na"}
Z_ACIMA, RAZAO_ACIMA = 3.5, 2.0
Z_MUITO, RAZAO_MUITO = 5.0, 4.0
ORDEM_NIVEL = {"sem_base": 0, "normal": 1, "acima": 2, "muito_acima": 3}


@dataclass
class Obs:
    compra_id: str
    numero_item: int
    sequencial: int
    descricao: str | None
    unidade: str
    material_servico: str | None
    catalogo: str | None
    preco: float


@dataclass
class ResultadoItem:
    obs: Obs
    metodo: str            # catalogo | descricao | -
    n_licitacoes: int
    mediana: float | None
    z: float | None
    razao: float | None
    nivel: str
    motivo: str | None = None   # por que ficou sem base (quando nivel = sem_base)


def texto_item(descricao: str | None) -> str:
    return normalizar(descricao)[:160]


def numeros(descricao: str | None) -> frozenset[str]:
    """Números da descrição (dosagem, capacidade, medidas): '100 mg', '12.000 BTUs' -> {'100'}, {'12000'}."""
    import re
    t = texto_item(descricao).replace(".", "").replace(",", ".")
    return frozenset(n.rstrip("0").rstrip(".") if "." in n else n for n in re.findall(r"\d+(?:\.\d+)?", t))


def palavras_significativas(descricao: str | None) -> int:
    import re
    return len({w for w in re.findall(r"[a-z]{3,}", texto_item(descricao)) if w not in _PARADAS})


def comparavel(o: "Obs") -> str | None:
    """Motivo para NÃO comparar a observação, ou None se ela é comparável."""
    if o.material_servico == "S" and o.unidade not in UNIDADES_MENSURAVEIS_SERVICO:
        return "servico_sem_unidade_mensuravel"
    if o.unidade == "nao_informada":
        return "unidade_nao_informada"
    return None


def _vizinhos_por_descricao(obs: list[Obs]) -> list[list[int]]:
    """Para cada observação, índices de observações com descrição parecida (mesma unidade e tipo)."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.neighbors import NearestNeighbors

    vizinhos: list[list[int]] = [[] for _ in obs]
    blocos: dict[tuple[str, str | None], list[int]] = defaultdict(list)
    for i, o in enumerate(obs):
        blocos[(o.unidade, o.material_servico)].append(i)
    for idx in blocos.values():
        if len(idx) < MIN_LICITACOES + 1:
            continue
        textos = [texto_item(obs[i].descricao) for i in idx]
        x = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=1).fit_transform(textos)
        nn = NearestNeighbors(metric="cosine", algorithm="brute").fit(x)
        _, vizinhos_bloco = nn.radius_neighbors(x, radius=1 - SIMILARIDADE_MIN)
        nums = [numeros(obs[i].descricao) for i in idx]
        for pos, viz in enumerate(vizinhos_bloco):
            # itens com especificação numérica diferente (100 mg x 500 mg, 9.000 x 12.000 BTUs) não são equivalentes
            vizinhos[idx[pos]] = [idx[v] for v in viz if v != pos and nums[v] == nums[pos]]
    return vizinhos


def _estatisticas(precos: list[float]) -> tuple[float, float, float]:
    logs = [math.log10(p) for p in precos]
    med = statistics.median(logs)
    mad = statistics.median(abs(x - med) for x in logs)
    escala = mad / 0.6745 if mad > 0 else 0.0
    if escala == 0 and len(logs) >= 4:
        q = statistics.quantiles(logs, n=4, method="inclusive")
        escala = (q[2] - q[0]) / 1.349
    return med, escala, statistics.median(precos)


def classificar(preco: float, precos_vizinhos: list[float]) -> tuple[float | None, float, float, str]:
    med_log, escala, mediana = _estatisticas(precos_vizinhos)
    razao = preco / mediana if mediana > 0 else math.inf
    x = math.log10(preco)
    z = (x - med_log) / escala if escala > 0 else (math.inf if x > med_log else 0.0)
    if z > Z_MUITO and razao >= RAZAO_MUITO:
        nivel = "muito_acima"
    elif z > Z_ACIMA and razao >= RAZAO_ACIMA:
        nivel = "acima"
    else:
        nivel = "normal"
    return (None if math.isinf(z) else z), razao, mediana, nivel


def calcular(obs: list[Obs]) -> list[ResultadoItem]:
    por_catalogo: dict[tuple, list[int]] = defaultdict(list)
    for i, o in enumerate(obs):
        if o.catalogo:
            por_catalogo[(o.catalogo, o.unidade)].append(i)
    viz_desc = _vizinhos_por_descricao(obs)

    resultados = []
    for i, o in enumerate(obs):
        motivo = comparavel(o)
        if motivo:
            resultados.append(ResultadoItem(o, "-", 0, None, None, None, "sem_base", motivo))
            continue
        if o.catalogo and len(por_catalogo[(o.catalogo, o.unidade)]) > 1:
            metodo, candidatos = "catalogo", por_catalogo[(o.catalogo, o.unidade)]
        elif o.unidade not in UNIDADES_CONTAGEM or palavras_significativas(o.descricao) >= MIN_PALAVRAS:
            metodo, candidatos = "descricao", viz_desc[i]
        else:
            resultados.append(ResultadoItem(o, "-", 0, None, None, None, "sem_base", "descricao_generica"))
            continue
        candidatos = [j for j in candidatos if comparavel(obs[j]) is None]
        # um preço por licitação vizinha (exclui a própria licitação)
        por_compra: dict[str, list[float]] = defaultdict(list)
        for j in candidatos:
            if j != i and obs[j].compra_id != o.compra_id:
                por_compra[obs[j].compra_id].append(obs[j].preco)
        precos = [statistics.median(v) for v in por_compra.values()]
        if len(precos) < MIN_LICITACOES:
            resultados.append(ResultadoItem(o, metodo if precos else "-", len(precos), None, None, None, "sem_base",
                                            "poucas_licitacoes"))
            continue
        q = statistics.quantiles([math.log10(p) for p in precos], n=4, method="inclusive")
        if q[2] - q[0] > MAX_DISPERSAO_LOG:
            resultados.append(ResultadoItem(o, metodo, len(precos), round(statistics.median(precos), 4), None, None,
                                            "sem_base", "itens_semelhantes_heterogeneos"))
            continue
        z, razao, mediana, nivel = classificar(o.preco, precos)
        resultados.append(ResultadoItem(o, metodo, len(precos), round(mediana, 4),
                                        None if z is None else round(z, 3), round(razao, 3), nivel))
    return resultados


# ------------------------------------------------------------------- banco
def _ler(conn) -> list[Obs]:
    linhas = conn.execute(
        """SELECT r.compra_id, r.numero_item, r.sequencial, i.descricao, i.unidade_norm, i.material_servico,
                  i.catalogo_codigo, r.valor_unitario
           FROM item_resultado r JOIN item_compra i USING (compra_id, numero_item)
           WHERE r.valor_unitario > 0"""
    ).fetchall()
    return [Obs(l[0], l[1], l[2], l[3], l[4] or "nao_informada", l[5], l[6], float(l[7])) for l in linhas]


def gravar(conn, resultados: list[ResultadoItem]) -> None:
    with conn.cursor() as cur:
        cur.execute("DELETE FROM item_preco_indicador")
        cur.executemany(
            """INSERT INTO item_preco_indicador (compra_id, numero_item, sequencial, metodo, n_licitacoes,
                   mediana_unitaria, z_robusto, razao_mediana, nivel, motivo)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            [(r.obs.compra_id, r.obs.numero_item, r.obs.sequencial, r.metodo, r.n_licitacoes,
              r.mediana, r.z, r.razao, r.nivel, r.motivo) for r in resultados],
        )
        # nível do contrato = pior nível entre os itens do mesmo fornecedor na licitação de origem
        cur.execute("DELETE FROM contrato_indicador_itens")
        cur.execute(
            """INSERT INTO contrato_indicador_itens (numero_controle_pncp, n_itens, n_itens_comparados,
                   n_itens_acima, nivel, pior_razao)
               SELECT c.numero_controle_pncp,
                      count(*),
                      count(*) FILTER (WHERE p.nivel <> 'sem_base'),
                      count(*) FILTER (WHERE p.nivel IN ('acima', 'muito_acima')),
                      CASE max(CASE p.nivel WHEN 'muito_acima' THEN 3 WHEN 'acima' THEN 2 WHEN 'normal' THEN 1 ELSE 0 END)
                           WHEN 3 THEN 'muito_acima' WHEN 2 THEN 'acima' WHEN 1 THEN 'normal' ELSE 'sem_base' END,
                      max(p.razao_mediana)
               FROM contrato c
               JOIN item_resultado r ON r.compra_id = c.numero_controle_compra AND r.fornecedor_ni = c.fornecedor_ni
               JOIN item_preco_indicador p USING (compra_id, numero_item, sequencial)
               GROUP BY c.numero_controle_pncp"""
        )


def relatorio(conn, resultados: list[ResultadoItem]) -> None:
    from collections import Counter

    total = len(resultados)
    print(f"\nObservações (resultados com preço): {total}")
    met = Counter(r.metodo for r in resultados)
    niv = Counter(r.nivel for r in resultados)
    print("Método:", dict(met))
    for n in ("normal", "acima", "muito_acima", "sem_base"):
        print(f"  {n:<12} {niv[n]:>6} ({niv[n] / max(total, 1):.1%})")
    comparados = [r for r in resultados if r.nivel != "sem_base"]
    print(f"Itens comparados: {len(comparados)} ({len(comparados) / max(total, 1):.1%})")
    sinal = sum(1 for r in comparados if r.nivel != "normal")
    print(f"Sinalizados entre os comparados: {sinal} ({sinal / max(len(comparados), 1):.1%})")
    print("Motivos sem base:", dict(Counter(r.motivo for r in resultados if r.nivel == "sem_base")))
    print("\n25 maiores razões entre os sinalizados:")
    for r in sorted((r for r in comparados if r.nivel != "normal"), key=lambda r: r.razao or 0, reverse=True)[:25]:
        print(f"  {r.nivel:<11} {r.razao:>7.1f}x  R$ {r.obs.preco:>12,.2f}  med R$ {r.mediana:>11,.2f} n={r.n_licitacoes:<3}"
              f" {r.metodo:<9} [{r.obs.unidade}] {(r.obs.descricao or '')[:80]}")
    c = conn.execute(
        "SELECT count(*), count(*) FILTER (WHERE n_itens_comparados > 0), "
        "count(*) FILTER (WHERE nivel IN ('acima','muito_acima')) FROM contrato_indicador_itens"
    ).fetchone()
    total_contratos = conn.execute("SELECT count(*) FROM contrato").fetchone()[0]
    print(f"\nContratos com itens ligados: {c[0]} de {total_contratos} | com itens comparados: {c[1]} | sinalizados: {c[2]}")


def main() -> None:
    from .db import conectar

    p = argparse.ArgumentParser(description="Recalcula o indicador de preço unitário por item")
    p.add_argument("--relatorio", action="store_true")
    args = p.parse_args()
    with conectar() as conn:
        resultados = calcular(_ler(conn))
        gravar(conn, resultados)
        print(f"Indicador por item recalculado: {len(resultados)} preços unitários.")
        if args.relatorio:
            relatorio(conn, resultados)


if __name__ == "__main__":
    main()
