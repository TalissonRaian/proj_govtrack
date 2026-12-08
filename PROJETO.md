# Govtrack — Acompanhamento de Licitações e Contratos Públicos de Rondônia

> Documento de visão do projeto · versão 0.2 · dezembro de 2026
>
> **Govtrack: Inteligência e Monitoramento de Contratos Públicos.** *Do dado público à informação estratégica.*

## 1. Visão geral

**Govtrack** é uma aplicação web, aberta e gratuita, que usa os dados do **Portal Nacional de Contratações Públicas (PNCP)** para tornar compreensíveis as compras públicas do **estado de Rondônia** (governo estadual, prefeituras e demais órgãos com sede em RO).

A aplicação tem três objetivos:

1. **Acompanhar a abertura de licitações**: quais contratações estão com propostas abertas, de quais órgãos e municípios.
2. **Acompanhar contratos**: quem contrata, quem fornece, quanto e por quanto tempo.
3. **Identificar contratos com valores atípicos**: destacar contratos cujo valor foge muito do padrão de contratos semelhantes.

### Público-alvo

| Público | Necessidade principal |
|---|---|
| **Agentes públicos** (gestores, controle interno, pregoeiros, tribunais de contas) | Visão consolidada de gastos, comparação de preços entre órgãos, triagem de contratos para análise |
| **População em geral** (cidadãos, jornalistas, conselhos, fornecedores) | Entender de forma simples onde o dinheiro público é gasto e acompanhar licitações do seu município |

### Contexto

- Projeto pessoal / portfólio.
- Acesso **100% público, sem login**.
- Escopo inicial: **somente Rondônia (UF = RO)**. A arquitetura deve permitir incluir outras UFs depois.

---

## 2. Escopo e roadmap

Os módulos seguem o guia de identidade visual (`docs/identidade-visual/identidade-descrita.txt`, seção 4). Status em 08/12/2026: ✅ pronto · 🟡 parcial · ⬜ a fazer.

### Fase 1: MVP (Dashboard e rankings) 🟡

- ✅ Painel com números do período, série mensal e rankings de órgãos, municípios, fornecedores e modalidades
- ✅ Filtros por período, município, esfera e órgão (compartilháveis pela URL)
- ✅ Página "Sobre os dados"
- ✅ Indicador de valor fora do padrão (seção 5), com card no painel e filtro na lista; recalibrar com o histórico completo
- ✅ Página **Contratos**: lista paginada com busca, filtros (situação, tipo, categoria, indicador), ordenação, detalhe cadastral e links para o contrato e a licitação no PNCP
- ✅ Situação dos contratos: vigente, vence em até 30 dias, encerrado, sem vigência informada

Escopo original da fase:

- **Painel geral de RO**
  - Total contratado no período (mês, ano, intervalo personalizado)
  - Quantidade de contratos e de licitações publicadas
  - Evolução mensal de valores contratados (gráfico de linha)
- **Rankings**
  - Órgãos que mais contrataram (valor e quantidade)
  - Municípios que mais contrataram
  - Fornecedores que mais receberam (por CNPJ/CPF)
  - Modalidades mais usadas (pregão, dispensa, inexigibilidade etc.)
- **Contratos com valor atípico** (lista com indicação do motivo; ver seção 5)
- **Filtros globais**: período, município, órgão, modalidade
- Página "**Sobre os dados**": fonte, frequência de atualização, limitações e metodologia

### Fase 2: Licitações abertas e busca

- Lista de **licitações com recebimento de propostas aberto** em RO, com prazo de encerramento, objeto, valor estimado e link para o edital/sistema de origem
- **Busca de contratos** por órgão, fornecedor (CNPJ/nome), objeto (texto), faixa de valor e período
- Página de detalhe do **contrato**, do **órgão** e do **fornecedor**

Módulos do guia de identidade que entram nesta fase:
- **Consulta de Contratos:** busca por número, órgão, fornecedor/CNPJ; filtros por município, ano, modalidade e situação; objeto, vigência e link para o registro original no PNCP
- **Órgãos Públicos e Fornecedores:** página de cada órgão (CNPJ, município, esfera, contratos, valores, histórico) e de cada fornecedor (contratos, valores, órgãos contratantes, histórico)

### Fase 3: Evoluções

- **Monitoramento:** contratos próximos do vencimento e vencidos, alterações de valor e de vigência, novos contratos, alterações sucessivas, divergências entre versões coletadas, alertas classificados por nível de atenção
- **Inteligência e Indicadores:** concentração por fornecedor, distribuição geográfica, comparação entre órgãos e entre fornecedores, padrões de contratação (sempre com critérios transparentes e sem tratar indicador como prova de irregularidade)
- **Relatórios e Transparência:** exportação em Excel e CSV, relatórios por órgão, fornecedor, município e período
- Alertas por e-mail/RSS (novas licitações por município/palavra-chave)
- Expansão para outras UFs

> O guia de identidade mostra uma tela de login. Ela **não** será implementada enquanto o Govtrack for 100% público; o login só entra se houver funções pessoais (favoritos, alertas por e-mail).

---

## 3. Fonte de dados: API de Consulta do PNCP

- **Documentação (Swagger):** https://pncp.gov.br/api/consulta/swagger-ui/index.html
- **Especificação OpenAPI:** https://pncp.gov.br/api/consulta/v3/api-docs
- **URL base:** `https://pncp.gov.br/api/consulta`
- Acesso público, sem autenticação. Datas no formato `yyyyMMdd`. Todas as consultas são paginadas (`pagina`, `tamanhoPagina`).

### 3.1 Endpoints utilizados

| Endpoint | Uso no Govtrack | Parâmetros obrigatórios | Filtro por UF? |
|---|---|---|---|
| `GET /v1/contratacoes/publicacao` | Licitações/contratações publicadas no período | `dataInicial`, `dataFinal`, `codigoModalidadeContratacao`, `pagina` | **Sim** (`uf=RO`, também `codigoMunicipioIbge`) |
| `GET /v1/contratacoes/proposta` | Licitações com propostas **em aberto** (Fase 2) | `dataFinal`, `pagina` | **Sim** (`uf=RO`) |
| `GET /v1/contratacoes/atualizacao` | Atualizações incrementais de contratações | `dataInicial`, `dataFinal`, `codigoModalidadeContratacao`, `pagina` | **Sim** |
| `GET /v1/contratos` | Contratos por data de publicação | `dataInicial`, `dataFinal`, `pagina` | **Não** (só `cnpjOrgao`) |
| `GET /v1/contratos/atualizacao` | Atualizações de contratos/empenhos (aditivos, alterações) | `dataInicial`, `dataFinal`, `pagina` | **Não** |
| `GET /v1/orgaos/{cnpj}/compras/{ano}/{sequencial}` | Detalhe de uma contratação | `cnpj`, `ano`, `sequencial` | n/a |
| `GET /v1/atas` | Atas de registro de preço (futuro) | `dataInicial`, `dataFinal`, `pagina` | Não |

> ⚠️ **Ponto de atenção:** o endpoint de **contratos não aceita filtro por UF**. Há duas estratégias:
> 1. Coletar todos os contratos do período e filtrar localmente por `unidadeOrgao.ufSigla == "RO"` (simples, mas baixa muitos dados).
> 2. Montar um cadastro dos **CNPJs dos órgãos de RO** (a partir das contratações, que têm filtro por UF) e consultar `/v1/contratos?cnpjOrgao=...` órgão a órgão.
>
> **Decisão (08/12/2026):** usar a **estratégia 2**, coletando só Rondônia. A estratégia 1 foi descartada: a API leva de 20 a 50 s por requisição, e baixar o Brasil inteiro levaria horas por mês.
> - O cadastro de órgãos de RO (`data/raw/orgaos_RO.json`) é montado a partir das licitações e propostas com `uf=RO` e cresce a cada execução.
> - Os contratos são consultados por `cnpjOrgao`, com o mês inteiro numa requisição e 3 órgãos em paralelo.
> - Resultado de nov/2026: 170 órgãos, 1.039 contratos de RO (R$ 218,9 mi), 1.185 licitações; cerca de 1 hora e 220 requisições.
> - Limitação: órgãos que só publicaram contratos, sem licitação no período coletado, ficam de fora até aparecerem numa licitação.
> - Não funcionaram: a API de busca do site (`/api/search`), que recusa conexões automatizadas, e `/api/pncp/v1/orgaos`, que ignora o filtro de UF.

### 3.2 Códigos de modalidade (`codigoModalidadeContratacao`)

Como o parâmetro é obrigatório em `/contratacoes/publicacao`, a coleta deve iterar sobre todas as modalidades:

| Código | Modalidade |
|---|---|
| 1 | Leilão eletrônico |
| 2 | Diálogo competitivo |
| 3 | Concurso |
| 4 | Concorrência eletrônica |
| 5 | Concorrência presencial |
| 6 | Pregão eletrônico |
| 7 | Pregão presencial |
| 8 | Dispensa de licitação |
| 9 | Inexigibilidade |
| 10 | Manifestação de interesse |
| 11 | Pré-qualificação |
| 12 | Credenciamento |
| 13 | Leilão presencial |

*(Confirmar a tabela no Manual de Integração do PNCP antes de codificar.)*

### 3.3 Campos principais

**Contratação** (`RecuperarCompraPublicacaoDTO`)
`numeroControlePNCP`, `orgaoEntidade`, `unidadeOrgao` (inclui UF e município), `modalidadeId`/`modalidadeNome`, `objetoCompra`, `valorTotalEstimado`, `valorTotalHomologado`, `dataPublicacaoPncp`, `dataAberturaProposta`, `dataEncerramentoProposta`, `situacaoCompraNome`, `srp`, `amparoLegal`, `linkSistemaOrigem`.

**Contrato** (`RecuperarContratoDTO`)
`numeroControlePNCP`, `numeroControlePncpCompra` (liga o contrato à licitação), `orgaoEntidade`, `unidadeOrgao`, `niFornecedor`, `nomeRazaoSocialFornecedor`, `tipoPessoa`, `tipoContrato`, `categoriaProcesso`, `objetoContrato`, `valorInicial`, `valorGlobal`, `valorAcumulado`, `valorParcela`, `numeroParcelas`, `dataAssinatura`, `dataVigenciaInicio`, `dataVigenciaFim`, `dataPublicacaoPncp`, `dataAtualizacaoGlobal`.

### 3.4 Boas práticas de consumo

- Respeitar a API pública: requisições sequenciais ou com baixa concorrência, *retry* com *backoff* exponencial para erros 429/5xx, timeout configurado.
- Consultar janelas curtas (1 dia por vez) para evitar paginação muito longa.
- Carga incremental diária usando os endpoints `/atualizacao` (pegam alterações e aditivos).
- Guardar o JSON bruto (camada *raw*) para poder reprocessar sem chamar a API de novo.

---

## 4. Arquitetura

```
             ┌──────────────────────┐
             │   API Consulta PNCP  │
             └──────────┬───────────┘
                        │ (coleta diária agendada)
             ┌──────────▼───────────┐
             │  ETL (Python)        │  coleta → filtra RO → normaliza
             │  httpx + pandas      │  → calcula indicadores/atípicos
             └──────────┬───────────┘
                        │
             ┌──────────▼───────────┐
             │     PostgreSQL       │  raw (JSONB) + tabelas tratadas
             └──────────┬───────────┘  + views/materialized views
                        │
             ┌──────────▼───────────┐
             │  API REST (FastAPI)  │  endpoints para o frontend
             └──────────┬───────────┘
                        │ JSON
             ┌──────────▼───────────┐
             │  Frontend (React)    │  dashboard, rankings, busca
             └──────────────────────┘
```

### 4.1 Stack

| Camada | Tecnologia |
|---|---|
| Coleta / ETL | Python 3.12, `httpx`, `pandas`, `tenacity` (retry); agendamento a definir (cron / Agendador do Windows / GitHub Actions) |
| Banco de dados | PostgreSQL 18 local (JSONB para dados brutos, views `vw_contrato` e `vw_contratacao`); esquema em `backend/db/schema.sql` |
| Backend | FastAPI, `psycopg` 3 com pool de conexões, SQL direto (sem ORM por enquanto); Alembic quando o esquema começar a mudar |
| Frontend | React 18 + Vite 5 + TypeScript, TanStack Query; gráficos próprios em HTML/SVG (sem biblioteca); CSS próprio com *tokens* da identidade visual; ícones Lucide; fontes Montserrat e Inter servidas pelo próprio site |
| Infra | Docker Compose para desenvolvimento; hospedagem de baixo custo (ex.: Render, Railway, Fly.io ou VPS) e frontend estático (Vercel/Netlify) |
| Qualidade | pytest, ruff, ESLint, CI no GitHub Actions |

### 4.2 Modelo de dados (inicial)

- `raw_contratacao` / `raw_contrato`: `numero_controle_pncp` (PK), `payload` JSONB, `coletado_em`
- `orgao`: `cnpj`, `razao_social`, `esfera`, `poder`
- `unidade`: `codigo`, `nome`, `municipio_ibge`, `municipio_nome`, `uf`, `orgao_cnpj`
- `fornecedor`: `ni` (CNPJ/CPF), `nome`, `tipo_pessoa`
- `contratacao`: `numero_controle_pncp`, `orgao_cnpj`, `unidade`, `modalidade_id`, `objeto`, `valor_estimado`, `valor_homologado`, `data_publicacao`, `data_abertura`, `data_encerramento`, `situacao`, `link_origem`
- `contrato`: `numero_controle_pncp`, `numero_controle_compra`, `orgao_cnpj`, `unidade`, `fornecedor_ni`, `objeto`, `categoria_objeto`, `valor_inicial`, `valor_global`, `valor_acumulado`, `data_assinatura`, `vigencia_inicio`, `vigencia_fim`, `data_publicacao`
- `contrato_atipico`: `numero_controle_pncp`, `grupo`, `valor`, `mediana_grupo`, `limite_superior`, `score`, `metodo`, `calculado_em`
- `execucao_etl`: log de cada coleta (período, registros, erros, duração)

### 4.3 API do Govtrack (rascunho)

| Método | Rota | Descrição |
|---|---|---|
| GET | `/api/resumo` | Indicadores gerais do período |
| GET | `/api/serie-mensal` | Valores contratados por mês |
| GET | `/api/rankings/orgaos` | Top órgãos |
| GET | `/api/rankings/municipios` | Top municípios |
| GET | `/api/rankings/fornecedores` | Top fornecedores |
| GET | `/api/rankings/modalidades` | Distribuição por modalidade |
| GET | `/api/contratos/atipicos` | Contratos com valor atípico |
| GET | `/api/licitacoes/abertas` | *(Fase 2)* Licitações com propostas abertas |
| GET | `/api/contratos` | *(Fase 2)* Busca de contratos |

Filtros comuns por *query string*: `inicio`, `fim`, `municipio`, `orgao`, `modalidade`.

---

## 5. Metodologia: contratos com valores atípicos

Abordagem escolhida: **estatística por objeto**, ou seja, comparar cada contrato com contratos de **objeto semelhante**.

### 5.1 Agrupamento por objeto

O campo `objetoContrato` é texto livre. Os contratos precisam ser agrupados em categorias comparáveis:

1. **Normalização do texto**: minúsculas, remoção de acentos, números de processo e *stopwords*.
2. **Classificação por categoria** (abordagem evolutiva):
   - v1: dicionário de palavras-chave (ex.: "combustível", "merenda/gêneros alimentícios", "locação de veículos", "medicamentos", "pavimentação", "material de expediente", "limpeza"...).
   - v2: agrupamento por similaridade (TF-IDF + clusterização) para descobrir categorias não mapeadas.
3. Segmentar também por **tipo de contrato** e, quando houver dados suficientes, por **porte do órgão**.

**Implementado (v1, 08/12/2026):** `backend/etl/categorias.py`, com 25 categorias por expressões regulares sobre o texto normalizado. A ordem das regras importa: as específicas vêm antes das genéricas. Em novembro/2026, 15,5% dos objetos ficaram em "outros". A v2 (TF-IDF) continua como evolução.

### 5.2 Regras estatísticas

Para cada grupo com **pelo menos 10 contratos** no período de referência (ex.: últimos 24 meses):

- **IQR (Tukey):** atípico se `valor > Q3 + 3 × IQR` (critério conservador para reduzir falsos positivos).
- **Z-score robusto (mediana/MAD):** `z = 0,6745 × (valor − mediana) / MAD`; atípico se `z > 3,5`.
- Calcular sobre **log(valor)**, porque valores de contrato têm distribuição muito assimétrica.
- Exibir para cada contrato sinalizado: valor, mediana do grupo, quantas vezes acima da mediana, tamanho do grupo e método usado.

**Parâmetros implementados** (`backend/etl/atipicos.py`, recalculado por `python -m etl.atipicos`):

| Item | Valor |
|---|---|
| Grupo de comparação | (categoria, contrato ou empenho) com ≥ 10 valores; senão a categoria inteira; senão "sem base de comparação". A categoria "outros" nunca é comparada |
| Escala | log10 do valor global; mediana e MAD (se o MAD for 0, usa IQR/1,349) |
| Acima do padrão | z robusto > 3,5 **e** valor ≥ 5 × a mediana do grupo |
| Muito acima do padrão | z robusto > 5 **e** valor ≥ 20 × a mediana do grupo |
| Valor não informado | valor nulo ou ≤ 0 |
| Saída | tabela `contrato_indicador` e view `vw_contrato_completo` |

A exigência de uma razão mínima em relação à mediana evita sinalizar grupos muito homogêneos, onde o z robusto fica alto mesmo para diferenças pequenas. Com dados de novembro/2026, 1,2% dos contratos foram sinalizados. **Recalibrar quando o histórico de jan–out/2026 estiver carregado.**

### 5.3 Comunicação responsável

- Usar sempre o termo **"valor fora do padrão"** ou **"atípico"**, nunca "irregular", "fraude" ou "superfaturado".
- Explicar na interface que um valor atípico **não indica irregularidade** (pode refletir quantidade, duração do contrato, escopo diferente ou erro de cadastro no PNCP) e serve apenas como **ponto de partida para análise**.
- Mostrar a metodologia de forma aberta na página "Sobre os dados".
- Ignorar ou sinalizar separadamente valores claramente inválidos (zero, negativos, ou valores absurdos que indicam erro de digitação).

---

## 6. Requisitos não funcionais

- **Acessibilidade:** seguir WCAG 2.1 AA / eMAG (contraste, navegação por teclado, textos alternativos em gráficos).
- **Linguagem simples:** termos técnicos sempre explicados (ex.: "inexigibilidade", "pregão").
- **Responsivo:** funcionar bem em celular, já que boa parte da população acessa por ele.
- **Desempenho:** rankings e painel servidos por *materialized views*, com resposta abaixo de 1 s.
- **Transparência dos dados:** exibir a data da última atualização e um link para o registro original no PNCP em cada contrato/licitação.
- **LGPD:** os dados são públicos, mas fornecedores **pessoa física** (CPF) devem ter o documento mascarado na interface (ex.: `***.123.456-**`).
- **Sem login**, sem coleta de dados pessoais dos visitantes.

---

## 7. Identidade visual

Arquivos de referência em `docs/identidade-visual/`: o guia (`identidade-descrita.txt`), a logo e o painel de identidade com os mockups.

### Marca

- **Nome:** Govtrack ("Gov" em azul institucional, "track" em azul tecnológico)
- **Descrição:** Inteligência e Monitoramento de Contratos Públicos
- **Slogan:** Do dado público à informação estratégica.
- **Logo no site:** recortes do arquivo original em `frontend/public/marca/` (`govtrack-icone.png`, `govtrack-logo.webp`), mais `favicon.png` e `apple-touch-icon.png`

### Paleta

| Cor | HEX | Uso no Govtrack |
|---|---|---|
| Azul institucional | `#0B2D5B` | Cabeçalho, títulos, card de destaque |
| Azul tecnológico | `#1E88E5` | Gráficos, botões principais, "track" da marca |
| Verde | `#00B894` | Indicadores positivos; faixa da marca |
| Amarelo | `#FBC02D` | Atenção e avisos (não significa irregularidade); faixa da marca |
| Cinza claro | `#F4F6FA` | Fundo das páginas |
| Branco | `#FFFFFF` | Cards, tabelas, formulários |
| Cinza escuro | `#344054` | Textos secundários |

**Ajustes de acessibilidade** (validados com contraste WCAG e simulação de daltonismo):
- **Links e textos pequenos:** `#1565C0` (5,8:1 sobre branco). O `#1E88E5` dá 3,6:1, o que só basta para texto grande e gráficos.
- **Tema escuro** (o guia não define): fundo `#071426`, cards `#0E1F38`, gráficos em `#3D9AEB`, cabeçalho `#08203F`.
- **Vermelho** fica reservado para erros e situações críticas, como o guia orienta.

### Tipografia e componentes

- **Montserrat** (600/700) em títulos; **Inter** no restante, inclusive números e tabelas.
- **Ícones:** só Lucide.
- **Cards:** brancos, borda discreta, cantos de 12 px e sombra leve; o número de destaque fica num card azul institucional com a faixa verde e amarela.
- **Gráficos:** uma cor por série, sem eixo duplo, com dica ao passar o mouse e botão "Ver tabela" em todos.
- Os *tokens* (variáveis CSS) ficam no topo de `frontend/src/styles.css`. Mudanças de cor devem ser feitas só ali.

---

## 8. Riscos e limitações

| Risco | Mitigação |
|---|---|
| Dados incompletos: nem todo órgão de RO publica tudo no PNCP | Avisar na interface; mostrar cobertura por órgão |
| Erros de cadastro (valores digitados errados) | Regras de validação no ETL; separar "valor suspeito de erro" de "valor atípico" |
| Endpoint de contratos sem filtro por UF | Estratégias da seção 3.1 |
| Instabilidade ou limite de requisições da API | Retry com backoff, coleta incremental, cache em banco |
| Objeto em texto livre dificulta comparação | Categorização evolutiva (seção 5.1) e grupos com tamanho mínimo |
| Interpretação equivocada dos alertas pelo público | Linguagem cuidadosa e metodologia explicada (seção 5.3) |

---

## 9. Estrutura de pastas

```
projeto_pncp/
├── PROJETO.md
├── docs/
│   └── identidade-visual/       # guia, logo e painel de identidade (originais)
├── data/                        # gerado pela coleta (fora do Git)
│   ├── raw/                     # JSONL brutos, cadastro de órgãos, checkpoints
│   ├── coleta.log
│   └── relatorio_volume.md
├── backend/
│   ├── .env                     # DATABASE_URL (fora do Git); modelo em .env.example
│   ├── requirements.txt
│   ├── db/schema.sql            # esquema do PostgreSQL (idempotente)
│   ├── etl/
│   │   ├── pncp_client.py       # cliente da API do PNCP (paginação, retry)
│   │   ├── coleta.py            # coleta de RO órgão a órgão, com checkpoint
│   │   ├── relatorio.py         # relatório de volume e qualidade
│   │   ├── db.py                # conexão; python -m etl.db init|check
│   │   ├── carga.py             # JSONL -> PostgreSQL (upsert)
│   │   └── historico.py         # coleta + carga mês a mês, vários bancos
│   ├── app/                     # API FastAPI (rotas, filtros, pool de conexões)
│   └── tests/                   # pytest (unitários + integração com o banco)
└── frontend/
    ├── public/marca/            # recortes da logo
    └── src/
        ├── api.ts               # tipos e hooks de consulta à API
        ├── format.ts            # formatação de moeda, datas, nomes
        ├── styles.css           # tokens da identidade visual e estilos
        └── components/          # cards, gráficos, filtros, páginas
```

### Comandos

| Tarefa | Comando (a partir de `backend/`) |
|---|---|
| Coletar um período | `.venv\Scripts\python -m etl.coleta --inicio 2026-11-01 --fim 2026-11-30` |
| Relatório de volume | `.venv\Scripts\python -m etl.relatorio` |
| Criar/atualizar tabelas | `.venv\Scripts\python -m etl.db init` |
| Carregar no banco | `.venv\Scripts\python -m etl.carga` |
| Testes | `.venv\Scripts\python -m pytest` |
| API | `.venv\Scripts\uvicorn app.main:app --reload` (docs em http://localhost:8000/docs) |
| Painel | `npm run dev` em `frontend/` (http://localhost:5173) |
| Histórico (vários meses) | `.venv\Scripts\python -m etl.historico --desde 2026-01 --ate 2026-10 --bancos .env .env.producao` |

---

## 10. Publicação e operação

### Onde está publicado

| Item | Valor |
|---|---|
| Site | **https://govtrack-gz6a.onrender.com** (painel, API em `/api/...`, documentação em `/docs`) |
| Código | https://github.com/TalissonRaian/proj_govtrack (público) |
| Servidor | Render, plano gratuito, região Virginia, serviço `govtrack` (Docker, definido em `render.yaml`) |
| Banco | Neon, projeto `red-boat-22779766`, região AWS US East (N. Virginia), PostgreSQL 18 |
| Publicado em | 08/12/2026 |

```
navegador ──HTTPS──> Render (Cloudflare) ──> container Docker
                                              ├─ painel React (arquivos estáticos)
                                              └─ API FastAPI ──> Neon (pooler, usuário govtrack_leitura)

seu computador: etl.coleta (API do PNCP) ──> data/raw ──> etl.carga ──> PostgreSQL local e Neon
```

### Credenciais (nunca no Git)

| Arquivo / local | Conteúdo | Uso |
|---|---|---|
| `backend/.env` | URL do PostgreSQL local | desenvolvimento |
| `backend/.env.producao` | URL do Neon com o dono do banco (`neondb_owner`) | `etl.db init`, `etl.carga` em produção |
| `backend/.env.producao.api` | URL do Neon com `govtrack_leitura` | valor de `API_DATABASE_URL` no Render |
| Render → Environment | `API_DATABASE_URL` | conexão da API em produção |

O usuário `govtrack_leitura` só tem permissão de `SELECT`, com `default_transaction_read_only = on` e `statement_timeout = 15s` definidos no próprio papel. Para trocar a senha, rode `python -m etl.db papel-leitura` com `GOVTRACK_ENV_FILE=.env.producao` e atualize a variável no Render.

### Publicar uma nova versão do código

Basta enviar para a branch `main` (`git push`): o Render monta a imagem e publica sozinho, em cerca de 5 a 15 minutos. O deploy só é concluído se `/api/saude` responder; se falhar, a versão anterior continua no ar. Na inicialização, o log do Render mostra o destino do banco (sem senha) e se a conexão funcionou.

### Atualizar os dados publicados

A coleta roda no seu computador (a API do PNCP é lenta demais para o plano gratuito do Render) e a carga envia para os dois bancos (a partir de `backend/`):

```
.venv\Scripts\python -m etl.coleta --inicio 2026-12-01 --fim 2026-12-31
.venv\Scripts\python -m etl.carga
set GOVTRACK_ENV_FILE=.env.producao && .venv\Scripts\python -m etl.carga
```

Para vários meses de uma vez, use `etl.historico`, que coleta mês a mês (do mais recente para o mais antigo) e carrega cada mês nos bancos indicados:

```
.venv\Scripts\python -m etl.historico --desde 2026-01 --ate 2026-10 --bancos .env .env.producao
```

### Limitações do plano gratuito

- **O servidor dorme** após 15 minutos sem acesso; a primeira visita depois disso leva cerca de 50 s. Para apresentações, abra o site um minuto antes.
- **O Neon suspende o banco** quando fica ocioso; a primeira consulta depois disso leva cerca de 1 s a mais. O pool da API descarta conexões encerradas.
- **Endereço:** o nome `govtrack.onrender.com` já pertencia a outro serviço, por isso o sufixo `-gz6a`. Um domínio próprio pode ser configurado depois, em Render → Settings → Custom Domains.

---

## 11. Próximos passos

1. [x] Criar o cliente da API do PNCP e testar a coleta de 1 mês de RO
2. [x] Medir o volume e escolher a estratégia de coleta (seção 3.1)
3. [x] Modelar o banco e carregar os dados (`schema.sql`, `etl.carga`)
4. [x] Implementar os endpoints de resumo e rankings
5. [x] Construir o painel no React
6. [x] Escrever a página "Sobre os dados"
7. [x] Aplicar a identidade visual
8. [x] Criar o repositório Git do projeto e publicar no GitHub
9. [x] Publicar a primeira versão (Render + Neon, seção 10)
10. [ ] Histórico: jan–out/2026 em andamento (iniciado em 08/12/2026); depois estender até 2023, período da Lei 14.133/2021
11. [ ] Agendar a coleta e a carga diárias
12. [ ] Situação dos contratos (vigentes, próximos do vencimento, encerrados)
13. [ ] Implementar a categorização de objetos e o cálculo de atípicos
14. [ ] Fase 2: Consulta de Contratos, páginas de Órgãos e Fornecedores

---

## 12. Referências

- PNCP: https://pncp.gov.br
- API de Consulta (Swagger): https://pncp.gov.br/api/consulta/swagger-ui/index.html
- Lei nº 14.133/2021 (Nova Lei de Licitações e Contratos)
- Manual de Integração do PNCP (tabelas de domínio: modalidades, situações, tipos de contrato)
- Guia de identidade visual: `docs/identidade-visual/identidade-descrita.txt`
