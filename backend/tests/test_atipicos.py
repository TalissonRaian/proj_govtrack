import pytest

from etl.atipicos import Entrada, calcular, classificar, tipo_grupo
from etl.categorias import OUTROS, categorizar


@pytest.mark.parametrize(
    "objeto, esperado",
    [
        ("AQUISIÇÃO DE MATERIAL DE CONSUMO (INSUMO HOSPITALAR - SERINGA).", "medicamentos"),
        ("VALOR EMPENHADO PARA COBRIR DESPESAS COM AQUISIÇÃO DE MEDICAMENTOS", "medicamentos"),
        ("AQUISIÇÃO DE MATERIAL DE CONSUMO (GÊNERO ALIMENTÍCIO PERECÍVEL).", "alimentacao"),
        ("Contratação De Empresa Especializada No Preparo E Fornecimento De Refeições", "servicos_alimentacao"),
        ("CADASTRO EMPENHO 26/2026 - CONTRATAÇÃO DE EMPRESA PARA O FORNECIMENTO DE ENERGIA ELÉTRICA", "concessionarias"),
        ("CONTRATAÇÃO DE SERVIÇOS DE LOCAÇÃO DE VEÍCULOS PARA ATENDER O DSEI", "locacao_veiculos_maquinas"),
        ("CONTRATAÇÃO DE SERVIÇOS DE LOCAÇÃO DE HORAS MÁQUINA", "locacao_veiculos_maquinas"),
        ("[LICITANET] - Locação de um imóvel bem localizado", "locacao_imoveis"),
        ("[LICITANET] - Aquisição De 01 (Um) Caminhão Novo, Tipo Toco", "veiculos"),
        ("CONTRATAÇÃO DE EMPRESA ESPECIALIZADA PARA REALIZAR A REFORMA DA QUADRA", "obras"),
        ("AQUISIÇÃO DE MATERIAIS DE MANUTENÇÃO PREDIAL", "material_construcao"),
        ("AQUISIÇÃO DE LICENÇAS DE SOFTWARES DE ENGENHARIA", "informatica"),
        ("Aquisição de material de limpeza (sacos de lixo, sabonete líquido e outros)", "limpeza"),
        ("Contratação de 03 (três) inscrições para a participação no 40º Congresso", "capacitacao_eventos"),
        ("EMPENHO PARA AQUISICAO DE MATERIAL DE CONSUMO (MATERIAL DE EXPEDIENTE)", "expediente"),
        ("Sistema de Registro de Preços para AQUISIÇÃO DE UNIFORMES E JALECOS", "uniformes"),
        ("Fornecimento de bebedouros elétricos, do tipo coluna", "mobiliario_equipamentos"),
        ("aquisição de água mineral e gás de cozinha (GLP)", "agua_gas"),
        ("Termo Aditivo a prorrogação do prazo de vigência do Contrato nº 123/2025", OUTROS),
        (None, OUTROS),
    ],
)
def test_categorizar(objeto, esperado):
    assert categorizar(objeto) == esperado


def test_tipo_grupo():
    assert tipo_grupo("Empenho") == "empenho"
    assert tipo_grupo("Contrato (termo inicial)") == "contrato"
    assert tipo_grupo(None) == "contrato"


def _grupo(valores, objeto="Aquisição de medicamentos", tipo="Empenho"):
    return [Entrada(f"id{i}", objeto, tipo, v) for i, v in enumerate(valores)]


def test_outlier_muito_acima_e_normais():
    # 20 valores entre 900 e 1.100 e um de 100.000 (cerca de 100 vezes a mediana)
    valores = [900 + 10 * i for i in range(20)] + [100_000]
    res = {r.id: r for r in calcular(_grupo(valores))}
    assert res["id20"].nivel == "muito_acima"
    assert res["id20"].razao_mediana > 50
    assert res["id20"].n_grupo == 21
    assert all(res[f"id{i}"].nivel == "normal" for i in range(20))


def test_acima_mas_nao_muito():
    valores = [1000 * (1 + (i % 5) * 0.05) for i in range(30)] + [8000]
    res = {r.id: r for r in calcular(_grupo(valores))}
    assert res["id30"].nivel == "acima"


def test_razao_minima_evita_falso_positivo_em_grupo_homogeneo():
    # grupo quase constante: z enorme, mas 2x a mediana não deve ser sinalizado
    valores = [1000.0] * 15 + [2000.0]
    res = {r.id: r for r in calcular(_grupo(valores))}
    assert res["id15"].nivel == "normal"


def test_grupo_pequeno_sem_base_e_valor_invalido():
    entradas = _grupo([100, 200, 300]) + [Entrada("zero", "medicamentos", "Empenho", 0),
                                          Entrada("nulo", "medicamentos", "Empenho", None)]
    res = {r.id: r for r in calcular(entradas)}
    assert res["id0"].nivel == "sem_base"
    assert res["zero"].nivel == "nao_informado"
    assert res["nulo"].nivel == "nao_informado"


def test_outros_nunca_e_comparado():
    res = calcular(_grupo([1000] * 30 + [10_000_000], objeto="Termo aditivo de prazo"))
    assert {r.nivel for r in res} == {"sem_base"}


def test_fallback_para_categoria_quando_tipo_tem_poucos():
    # 12 empenhos + 3 contratos de medicamentos: os contratos usam o grupo da categoria inteira
    entradas = _grupo([1000] * 12) + [Entrada(f"c{i}", "medicamentos", "Contrato (termo inicial)", 1000) for i in range(3)]
    res = {r.id: r for r in calcular(entradas)}
    assert res["c0"].grupo == "medicamentos" and res["c0"].n_grupo == 15
    assert res["id0"].grupo == "medicamentos|empenho"


def test_classificar_escala_zero():
    z, razao, nivel = classificar(50_000, 3.0, 0.0, 1000)
    assert nivel == "muito_acima" and razao == 50
