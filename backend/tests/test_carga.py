from etl.carga import linha_contratacao, linha_contrato, linha_fornecedor, linha_unidade

CONTRATO = {
    "numeroControlePNCP": "05903125000145-2-000818/2026",
    "numeroControlePncpCompra": "05903125000145-1-000308/2026",
    "orgaoEntidade": {"cnpj": "05903125000145", "razaoSocial": "MUNICIPIO DE PORTO VELHO"},
    "unidadeOrgao": {"codigoUnidade": "1", "nomeUnidade": "PGM", "codigoIbge": "1100205",
                     "municipioNome": "Porto Velho", "ufSigla": "RO"},
    "niFornecedor": "39423535000100",
    "nomeRazaoSocialFornecedor": "UNBOX EVENTOS LTDA",
    "tipoPessoa": "PJ",
    "tipoContrato": {"id": 7, "nome": "Empenho"},
    "categoriaProcesso": {"id": 8, "nome": "Serviços"},
    "valorGlobal": 1500.0,
    "dataAssinatura": "2026-10-26",
    "dataAtualizacaoGlobal": "2026-11-03T10:07:32",
}


def test_linha_contrato_extrai_nomes_de_objetos():
    linha = linha_contrato(CONTRATO)
    assert linha[0] == "05903125000145-2-000818/2026"
    assert linha[3] == "1"  # unidade
    assert linha[7] == "Empenho"
    assert linha[8] == "Serviços"
    assert linha[11] == 1500.0
    assert linha[-1] == "2026-11-03T10:07:32"


def test_unidade_e_fornecedor():
    assert linha_unidade(CONTRATO) == ("05903125000145", "1", "PGM", "1100205", "Porto Velho", "RO")
    assert linha_fornecedor(CONTRATO) == ("39423535000100", "UNBOX EVENTOS LTDA", "PJ")
    assert linha_fornecedor({"niFornecedor": None}) is None


def test_linha_contratacao_campos_opcionais_ausentes():
    r = {
        "numeroControlePNCP": "x-1-1/2026",
        "orgaoEntidade": {"cnpj": "1"},
        "unidadeOrgao": {"codigoUnidade": "9"},
        "amparoLegal": {"nome": "Lei 14.133/2021, Art. 28, I"},
        "dataAtualizacao": "2026-11-03T06:54:12",
    }
    linha = linha_contratacao(r)
    assert linha[9] == "Lei 14.133/2021, Art. 28, I"
    assert linha[11] is None  # valor estimado ausente
    assert linha[-1] == "2026-11-03T06:54:12"  # cai para dataAtualizacao
