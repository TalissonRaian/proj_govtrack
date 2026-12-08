"""Configurações do ETL."""
from pathlib import Path

BASE_URL = "https://pncp.gov.br/api/consulta"
USER_AGENT = "govtrack-etl/0.1"
TIMEOUT_SEGUNDOS = 60.0
PAUSA_ENTRE_REQUISICOES = 0.2  # segundos; respeita a API pública
MAX_TENTATIVAS = 5

UF = "RO"

# Limites de tamanhoPagina conforme o OpenAPI (/api/consulta/v3/api-docs)
TAM_PAGINA_CONTRATOS = 500
TAM_PAGINA_CONTRATACOES = 50

# Códigos de modalidade de contratação (Manual de Integração do PNCP)
MODALIDADES = {
    1: "Leilão eletrônico",
    2: "Diálogo competitivo",
    3: "Concurso",
    4: "Concorrência eletrônica",
    5: "Concorrência presencial",
    6: "Pregão eletrônico",
    7: "Pregão presencial",
    8: "Dispensa de licitação",
    9: "Inexigibilidade",
    10: "Manifestação de interesse",
    11: "Pré-qualificação",
    12: "Credenciamento",
    13: "Leilão presencial",
}

RAIZ_PROJETO = Path(__file__).resolve().parents[2]
DIR_DATA = RAIZ_PROJETO / "data"
DIR_RAW = DIR_DATA / "raw"
