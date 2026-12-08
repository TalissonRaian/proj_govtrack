import pytest

from etl.precos import Obs, calcular
from etl.unidades import normalizar_unidade


@pytest.mark.parametrize(
    "bruta, esperada",
    [("UND", "unidade"), ("Unidade", "unidade"), ("UNID.", "unidade"), ("KG", "kg"), ("Quilo", "kg"),
     ("PCT", "pacote"), ("Serviço", "servico"), ("MÊS", "mes"), ("Embalagem 500 FL", "embalagem 500 fl"),
     (None, "nao_informada"), ("", "nao_informada")],
)
def test_normalizar_unidade(bruta, esperada):
    assert normalizar_unidade(bruta) == esperada


def _obs(compra, preco, descricao="ARROZ BRANCO TIPO 1 PACOTE", unidade="kg", catalogo=None, item=1, ms="M"):
    return Obs(compra, item, 1, descricao, unidade, ms, catalogo, preco)


def test_preco_muito_acima_por_descricao():
    obs = [_obs(f"c{i}", 5.0 + 0.1 * i) for i in range(10)] + [_obs("caro", 60.0)]
    res = {r.obs.compra_id: r for r in calcular(obs)}
    assert res["caro"].nivel == "muito_acima"
    assert res["caro"].metodo == "descricao"
    assert res["caro"].n_licitacoes == 10
    assert res["caro"].razao > 10
    assert all(res[f"c{i}"].nivel == "normal" for i in range(10))


def test_unidade_diferente_nao_e_comparada():
    obs = [_obs(f"c{i}", 5.0) for i in range(10)] + [_obs("fardo", 150.0, unidade="fardo")]
    res = {r.obs.compra_id: r for r in calcular(obs)}
    assert res["fardo"].nivel == "sem_base"


def test_descricao_diferente_nao_e_comparada():
    obs = [_obs(f"c{i}", 5.0) for i in range(10)] + [_obs("x", 900.0, descricao="NOTEBOOK 16GB SSD 512GB")]
    res = {r.obs.compra_id: r for r in calcular(obs)}
    assert res["x"].nivel == "sem_base"


def test_mesma_licitacao_nao_conta_como_base():
    # 10 itens iguais na MESMA licitação não formam base de comparação
    obs = [_obs("unica", 5.0, item=i) for i in range(10)] + [_obs("outra", 50.0)]
    res = calcular(obs)
    assert {r.nivel for r in res} == {"sem_base"}


def test_catalogo_tem_prioridade_sobre_descricao():
    # descrições muito diferentes, mas mesmo código de catálogo e unidade
    obs = [_obs(f"c{i}", 10.0, descricao=f"texto livre {i} qualquer", catalogo="461821") for i in range(6)]
    obs.append(_obs("caro", 100.0, descricao="outro texto", catalogo="461821"))
    res = {r.obs.compra_id: r for r in calcular(obs)}
    assert res["caro"].metodo == "catalogo" and res["caro"].nivel == "muito_acima"


def test_diferenca_pequena_nao_sinaliza():
    obs = [_obs(f"c{i}", 10.0) for i in range(10)] + [_obs("pouco", 15.0)]
    res = {r.obs.compra_id: r for r in calcular(obs)}
    assert res["pouco"].nivel == "normal"


def test_servico_sem_unidade_mensuravel_nao_e_comparado():
    obs = [_obs(f"c{i}", 30.0, descricao="Fornecimento de refeições tipo marmitex", unidade="unidade", ms="S") for i in range(10)]
    obs.append(_obs("evento", 1600.0, descricao="Fornecimento de refeições tipo marmitex", unidade="unidade", ms="S"))
    res = {r.obs.compra_id: r for r in calcular(obs)}
    assert res["evento"].nivel == "sem_base" and res["evento"].motivo == "servico_sem_unidade_mensuravel"


def test_servico_com_unidade_mensuravel_e_comparado():
    obs = [_obs(f"c{i}", 5.0, descricao="Locação de veículo tipo caminhonete", unidade="km", ms="S") for i in range(10)]
    obs.append(_obs("caro", 60.0, descricao="Locação de veículo tipo caminhonete", unidade="km", ms="S"))
    res = {r.obs.compra_id: r for r in calcular(obs)}
    assert res["caro"].nivel == "muito_acima"


def test_descricao_generica_em_unidade_nao_e_comparada_mas_em_kg_e():
    gen = [_obs(f"c{i}", 1.0, descricao="Seringa", unidade="unidade") for i in range(10)] + [_obs("g", 30.0, descricao="Seringa", unidade="unidade")]
    res = {r.obs.compra_id: r for r in calcular(gen)}
    assert res["g"].motivo == "descricao_generica"
    kg = [_obs(f"c{i}", 4.0, descricao="Beterraba", unidade="kg") for i in range(10)] + [_obs("k", 40.0, descricao="Beterraba", unidade="kg")]
    res = {r.obs.compra_id: r for r in calcular(kg)}
    assert res["k"].nivel == "muito_acima"


def test_especificacao_numerica_diferente_nao_e_equivalente():
    obs = [_obs(f"c{i}", 0.06, descricao="Atenolol 25 mg comprimido", unidade="comprimido") for i in range(10)]
    obs.append(_obs("forte", 0.80, descricao="Atenolol 100 mg comprimido", unidade="comprimido"))
    res = {r.obs.compra_id: r for r in calcular(obs)}
    assert res["forte"].nivel == "sem_base"


def test_numeros_da_descricao():
    from etl.precos import numeros
    assert numeros("Ar condicionado 12.000 BTUs") == {"12000"}
    assert numeros("Carbonato de cálcio 1,25 g") == {"1.25"}
    assert numeros("Beterraba") == frozenset()
