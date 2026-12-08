"""Carga dos itens e resultados (data/raw/itens/*.json) no PostgreSQL.

Uso (a partir da pasta backend; respeita GOVTRACK_ENV_FILE):
    python -m etl.carga_itens
Idempotente: regrava os itens de cada licitação presente nos arquivos.
"""
from __future__ import annotations

import glob
import json
import logging

from . import config
from .db import conectar
from .unidades import normalizar_unidade

log = logging.getLogger("etl.carga_itens")


def _ms(v: str | None) -> str | None:
    return {"M": "M", "S": "S"}.get((v or "").strip().upper()[:1]) if v else None


def linhas_de(arquivo_json: dict) -> tuple[list[tuple], list[tuple]]:
    compra = arquivo_json["compra"]
    itens, resultados = [], []
    for i in arquivo_json["itens"]:
        itens.append((
            compra, i["numeroItem"], i.get("descricao"), _ms(i.get("materialOuServico")),
            i.get("unidadeMedida"), normalizar_unidade(i.get("unidadeMedida")), i.get("quantidade"),
            i.get("valorUnitarioEstimado"), i.get("valorTotal"),
            i.get("catalogoCodigoItem"), i.get("ncmNbsCodigo"), bool(i.get("temResultado")),
        ))
    for numero, lista in (arquivo_json.get("resultados") or {}).items():
        for r in lista or []:
            resultados.append((
                compra, int(numero), r.get("sequencialResultado") or 1, r.get("niFornecedor"),
                r.get("nomeRazaoSocialFornecedor"), r.get("quantidadeHomologada"), r.get("valorUnitarioHomologado"),
                r.get("valorTotalHomologado"), r.get("dataResultado"), r.get("situacaoCompraItemResultadoNome"),
            ))
    return itens, resultados


def carregar() -> dict[str, int]:
    arquivos = sorted(glob.glob(str(config.DIR_RAW / "itens" / "*.json")))
    compras, itens, resultados = [], [], []
    for a in arquivos:
        d = json.loads(open(a, encoding="utf-8").read())
        i, r = linhas_de(d)
        compras.append(d["compra"])
        itens += i
        resultados += r
    with conectar() as conn, conn.cursor() as cur:
        # regrava as licitações presentes nos arquivos (resultados caem em cascata)
        cur.execute("DELETE FROM item_compra WHERE compra_id = ANY(%s)", (compras,))
        cur.executemany(
            """INSERT INTO item_compra (compra_id, numero_item, descricao, material_servico, unidade, unidade_norm,
                   quantidade, valor_unitario_estimado, valor_total, catalogo_codigo, ncm_nbs, tem_resultado)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            itens,
        )
        cur.executemany(
            """INSERT INTO item_resultado (compra_id, numero_item, sequencial, fornecedor_ni, fornecedor_nome,
                   quantidade, valor_unitario, valor_total, data_resultado, situacao)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::timestamp, %s)
               ON CONFLICT DO NOTHING""",
            resultados,
        )
    return {"licitacoes": len(compras), "itens": len(itens), "resultados": len(resultados)}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    log.info("Carga de itens concluída: %s", carregar())
