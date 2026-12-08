"""Classificação do objeto do contrato em categorias comparáveis.

O objeto no PNCP é texto livre. Para comparar valores "de contratos parecidos", cada objeto é
classificado por expressões regulares aplicadas ao texto normalizado (minúsculas, sem acentos).
A ORDEM importa: regras mais específicas vêm antes das genéricas (ex.: "material de construção"
antes de "obras"; "serviços de limpeza" antes de "material de limpeza").
"""
from __future__ import annotations

import re
import unicodedata

OUTROS = "outros"

# (código, rótulo exibido, padrão regex sobre o texto normalizado)
_REGRAS: list[tuple[str, str, str]] = [
    ("concessionarias", "Energia, água e telecomunicações",
     r"energia eletrica|fornecimento de agua|agua e esgoto|telefonia|link de (dados|internet)|(servicos?|pontos?)( \w+){0,2} de internet|transporte de dados|correios|postais"),
    ("combustivel", "Combustíveis e lubrificantes",
     r"combustive|gasolina|diesel|etanol|lubrificante|abastecimento de (veiculos|frota|maquinas)"),
    ("transporte_escolar", "Transporte escolar", r"transporte escolar"),
    ("agua_gas", "Água mineral e gás de cozinha", r"agua mineral|gas de cozinha|\bglp\b|recarga de gas|botijo"),
    ("viagens", "Passagens, hospedagem e viagens", r"passage(m|ns)|hospedage|hotel|agenciamento de viage|diarias de hotel"),
    ("locacao_imoveis", "Locação de imóveis", r"(locacao|aluguel) d[eo] (um )?(imovel|predio|sala|galpao)|locacao de imove"),
    ("locacao_veiculos_maquinas", "Locação de veículos e máquinas",
     r"(locacao|aluguel) de (veicul|maquin|caminh|onibus|micro-?onibus|van|equipamentos pesados|horas)|horas?[ -]maquina|frete"),
    ("manutencao_veiculos", "Manutenção de veículos e peças",
     r"pneu|autopeca|pecas (automotivas|e acessorios|para (veiculos|maquinas))|(manutencao|revisao|oficina)\w*( \w+){0,4} (veicul|frota|maquinas)|servicos? de (mecanica|solda|torno|funilaria|retifica)"),
    ("veiculos", "Aquisição de veículos e máquinas",
     r"(aquisicao|compra)( \w+){0,4} (veiculo|caminhao|ambulancia|onibus|micro-?onibus|van|motocicleta|trator|retroescavadeira|motoniveladora|pa carregadeira)|caminhao|ambulancia|trator|implementos? agricola|equipamentos? agricola|grade niveladora"),
    ("medicamentos", "Medicamentos e material hospitalar",
     r"medicament|farmac|comprimido|insumos? (hospitalar|medic|odontolog)|materia(l|is) (hospitalar|medic|odontolog|ambulatorial|laboratori)|penso|seringa|reagente|odontolog"),
    ("servicos_saude", "Serviços de saúde",
     r"(servicos|atendimento|procedimentos|plantoes?|consultas)( \w+){0,3} (medic|hospitalar|de saude|cirurgic|de exames|laboratoriais|fisioterap|psicolog)|exames (laboratoriais|de imagem)|clinica"),
    # serviços de refeição (preparo/fornecimento contínuo) custam muito mais que compras de gêneros
    ("servicos_alimentacao", "Serviços de refeições e buffet",
     r"(preparo|fornecimento|servicos?)( \w+){0,4} (refeic|alimentacao|marmit|quentinha|almoco|jantar|lanches)|refeicoes? (prontas|preparadas)|marmitex|buffet|coffee[ -]break|abate de animais"),
    ("alimentacao", "Gêneros alimentícios",
     r"generos? alimenticio|alimenta|aliment(o|icio)|merenda|refeic|lanche|cafe (torrado|em po|moido)|carnes?|hortifrut|agricultura familiar|pnae|cestas? basica|marmit|kit lanche|paes|mercado"),
    ("servicos_gerais", "Limpeza, conservação e apoio (serviços)",
     r"(servicos?|prestacao) de (limpeza|conservacao|copeiragem|mao de obra|apoio administrativo|portaria|recepcao)|terceiriza|poda|rocada|rocagem|jardinagem|dedetiza"),
    ("vigilancia", "Vigilância e segurança", r"vigilancia|seguranca patrimonial|monitoramento eletronico|alarme"),
    ("limpeza", "Material de limpeza e higiene",
     r"material(is)? de limpeza|produtos? de limpeza|higiene|saneantes?|copa e cozinha|descartave|sacos? de lixo|papel higienico"),
    ("consultoria", "Consultoria, assessoria e serviços técnicos",
     r"consultoria|assessoria|auditoria|advocac|juridic|contabil|pericia|laudo|projetos? (arquitetonic|executiv|de engenharia)"),
    ("informatica", "Informática e tecnologia",
     r"informatica|software|licenc(a|as) d|computador|notebook|impressora|toner|tecnologia da informacao|sistema (de gestao|integrado|informatizado)|desenvolvimento de sistema|outsourcing de impressao|nobreak|servidor(es)? de rede|monitor(es)? (lcd|led)|wi-?fi|ponto de acesso|switch|cabeamento estruturado"),
    ("material_construcao", "Material de construção e manutenção predial",
     r"materia(l|is) (de construcao|eletric|hidraulic|civis|de saneamento|para manutencao)|manutencao predial|manutencao de bens imoveis|ferragens|ferramentas"),
    ("obras", "Obras e serviços de engenharia",
     r"\bobras?\b|paviment|recapeamento|reforma|construcao d[eoa]|ampliacao|drenagem|asfalt|engenharia|quadra poliesportiva|cobertura metalica|estrutura metalica|terraplenagem|ponte|bueiro"),
    ("capacitacao_eventos", "Capacitação, eventos e inscrições",
     r"inscric|capacitac|curso|treinamento|congresso|seminario|eventos?\b|palestra|formacao (continuada|de professores)|ornamentac|sonorizac|show"),
    ("publicidade", "Publicidade e material gráfico",
     r"publicidade|divulgacao|propaganda|comunicacao visual|materia(l|is) grafic|insumos graficos|grafica|impressos|banners?|sinalizacao|brindes|decoracao"),
    ("expediente", "Material de expediente e didático",
     r"expediente|materia(l|is) de escritorio|pape(l|is)\b|materia(l|is) (didatic|escolar|pedagogic|esportiv)|livros?"),
    ("uniformes", "Uniformes e vestuário", r"uniforme|fardamento|jaleco|vestuario|camiseta|enxoval|calcados|botas?"),
    ("mobiliario_equipamentos", "Mobiliário e equipamentos",
     r"mobiliario|moveis|cadeiras?|mesas?|armario|ar[- ]condicionado|climatizac|bebedouro|eletrodomestic|estantes?|divisorias|prateleiras|eletroeletronic|material permanente|equipamentos?"),
]

_COMPILADAS = [(cod, rot, re.compile(pad)) for cod, rot, pad in _REGRAS]
ROTULOS: dict[str, str] = {cod: rot for cod, rot, _ in _REGRAS} | {OUTROS: "Outros / não classificado"}


def normalizar(texto: str | None) -> str:
    s = unicodedata.normalize("NFKD", (texto or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s)


def categorizar(objeto: str | None) -> str:
    """Retorna o código da categoria do objeto (ou 'outros')."""
    t = normalizar(objeto)
    for cod, _, rx in _COMPILADAS:
        if rx.search(t):
            return cod
    return OUTROS
