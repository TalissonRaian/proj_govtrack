"""Relatório de volume e qualidade da coleta de Rondônia.

Uso (a partir da pasta backend):
    python -m etl.relatorio
Gera data/relatorio_volume.md e imprime no terminal.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from . import config


def _ler_jsonl(arquivos: list[Path]) -> list[dict]:
    registros: list[dict] = []
    for arq in arquivos:
        with arq.open(encoding="utf-8") as f:
            registros.extend(json.loads(linha) for linha in f if linha.strip())
    return registros


def _tabela(df: pd.DataFrame) -> str:
    if df.empty:
        return "_(sem dados)_\n"
    df = df.astype(str)
    linhas = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    linhas += ["| " + " | ".join(r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(linhas) + "\n"


def _brl(v: float) -> str:
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def gerar() -> str:
    raw = config.DIR_RAW
    uf = config.UF
    out: list[str] = [f"# Relatório de volume: coleta PNCP ({uf})\n"]

    cadastro_path = raw / f"orgaos_{uf}.json"
    cadastro = json.loads(cadastro_path.read_text(encoding="utf-8")) if cadastro_path.exists() else {}

    # ------------------------------------------------------------- contratos
    out.append("## Contratos (`/v1/contratos?cnpjOrgao=`, órgão a órgão)\n")
    stats_rows = []
    for arq in sorted((raw / "contratos").glob("*/_stats.json")):
        for cnpj, info in json.loads(arq.read_text(encoding="utf-8")).items():
            stats_rows.append({"periodo": arq.parent.name, "cnpj": cnpj, **info})
    st = pd.DataFrame(stats_rows)
    contratos = pd.json_normalize(_ler_jsonl(sorted((raw / "contratos").glob("*/*.jsonl"))))

    if st.empty:
        out.append("_Nenhum órgão consultado._\n")
    else:
        com_contrato = int((st.total_uf > 0).sum())
        out.append(
            f"- Períodos: {', '.join(sorted(st.periodo.unique()))}\n"
            f"- Órgãos no cadastro: **{len(cadastro)}**; consultados: **{len(st)}**; "
            f"com contratos no período: **{com_contrato}**\n"
            f"- Contratos de {uf}: **{int(st.total_uf.sum()):,}**\n"
            f"- Tempo por órgão: média {st.segundos.mean():,.0f}s, máximo {st.segundos.max():,.0f}s; "
            f"soma {st.segundos.sum() / 60:,.1f} min (dividida pelo nº de workers em paralelo)\n"
        )
        descartados = int((st.total_orgao - st.total_uf).sum())
        if descartados:
            out.append(f"- Contratos de órgãos de {uf} com unidade em outra UF (descartados): {descartados}\n")

    if not contratos.empty:
        for col in ("valorGlobal", "valorInicial"):
            if col in contratos:
                contratos[col] = pd.to_numeric(contratos[col], errors="coerce")
        out.append(
            f"\n### Contratos de {uf}\n"
            f"- Valor global somado: **{_brl(contratos['valorGlobal'].sum())}**\n"
            f"- Fornecedores distintos: **{contratos['niFornecedor'].nunique()}**\n"
        )
        top_org = (
            contratos.groupby("orgaoEntidade.razaoSocial")["valorGlobal"]
            .agg(qtd="count", valor="sum").sort_values("valor", ascending=False).head(10)
            .reset_index().rename(columns={"orgaoEntidade.razaoSocial": "órgão"})
        )
        top_org["valor"] = top_org["valor"].map(_brl)
        out.append("\n**Top 10 órgãos (valor global)**\n\n" + _tabela(top_org))

        top_mun = (
            contratos.groupby("unidadeOrgao.municipioNome")["valorGlobal"]
            .agg(qtd="count", valor="sum").sort_values("valor", ascending=False).head(10)
            .reset_index().rename(columns={"unidadeOrgao.municipioNome": "município"})
        )
        top_mun["valor"] = top_mun["valor"].map(_brl)
        out.append("\n**Top 10 municípios (valor global)**\n\n" + _tabela(top_mun))

        top_forn = (
            contratos.groupby(["niFornecedor", "nomeRazaoSocialFornecedor"])["valorGlobal"]
            .agg(qtd="count", valor="sum").sort_values("valor", ascending=False).head(10)
            .reset_index().drop(columns="niFornecedor")
            .rename(columns={"nomeRazaoSocialFornecedor": "fornecedor"})
        )
        top_forn["valor"] = top_forn["valor"].map(_brl)
        out.append("\n**Top 10 fornecedores (valor global)**\n\n" + _tabela(top_forn))

        out.append("\n### Qualidade dos dados\n")
        for col in ("valorGlobal", "valorInicial"):
            if col in contratos:
                s = contratos[col]
                out.append(
                    f"- `{col}`: {int(s.isna().sum())} nulos, {int((s == 0).sum())} iguais a zero, "
                    f"{int((s < 0).sum())} negativos\n"
                )
        if "numeroControlePncpCompra" in contratos:
            sem_compra = int(contratos["numeroControlePncpCompra"].isna().sum())
            out.append(f"- Contratos sem `numeroControlePncpCompra` (sem vínculo com licitação): {sem_compra}\n")
        if "tipoContrato.nome" in contratos:
            tipos = contratos["tipoContrato.nome"].value_counts().reset_index()
            tipos.columns = ["tipo de contrato", "qtd"]
            out.append("\n" + _tabela(tipos))

    # ----------------------------------------------------------- contratações
    out.append(f"\n## Contratações de {uf} (`/v1/contratacoes/publicacao?uf={uf}`)\n")
    contratacoes = pd.json_normalize(_ler_jsonl(sorted((raw / "contratacoes").glob("*.jsonl"))))
    if contratacoes.empty:
        out.append("_Nenhuma contratação coletada._\n")
    else:
        contratacoes = contratacoes.drop_duplicates("numeroControlePNCP")
        contratacoes["valorTotalEstimado"] = pd.to_numeric(contratacoes["valorTotalEstimado"], errors="coerce")
        por_mod = (
            contratacoes.groupby("modalidadeNome")["valorTotalEstimado"]
            .agg(qtd="count", valor_estimado="sum").sort_values("qtd", ascending=False).reset_index()
        )
        por_mod["valor_estimado"] = por_mod["valor_estimado"].map(_brl)
        out.append(f"- Total: **{len(contratacoes):,}**\n\n" + _tabela(por_mod))
        por_mun = contratacoes["unidadeOrgao.municipioNome"].value_counts().head(10).reset_index()
        por_mun.columns = ["município", "qtd"]
        out.append("\n**Top 10 municípios (quantidade)**\n\n" + _tabela(por_mun))

    arq_prop = raw / f"propostas_abertas_{uf}.jsonl"
    if arq_prop.exists():
        out.append(f"\n## Licitações com propostas abertas em {uf}\n- Total: **{len(_ler_jsonl([arq_prop])):,}**\n")

    out.append(
        "\n## Limitação conhecida\n"
        f"O cadastro de órgãos de {uf} é montado a partir das licitações e propostas publicadas. "
        "Órgãos que publicaram contratos mas nenhuma licitação nos períodos coletados ainda não estão nele. "
        "A cobertura aumenta a cada execução, e coletar um período maior de licitações amplia o cadastro.\n"
    )
    return "".join(out)


def main() -> None:
    texto = gerar()
    destino = config.DIR_DATA / "relatorio_volume.md"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(texto, encoding="utf-8")
    print(texto)
    print(f"\nRelatório salvo em {destino}")


if __name__ == "__main__":
    main()
