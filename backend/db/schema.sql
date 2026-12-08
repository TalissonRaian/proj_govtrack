-- Esquema do banco do Govtrack (PostgreSQL 16+). Idempotente: pode ser reaplicado.

-- ---------------------------------------------------------------- camada raw
CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.contratacao (
    numero_controle_pncp text PRIMARY KEY,
    payload              jsonb       NOT NULL,
    arquivo_origem       text,
    carregado_em         timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS raw.contrato (
    numero_controle_pncp text PRIMARY KEY,
    payload              jsonb       NOT NULL,
    arquivo_origem       text,
    carregado_em         timestamptz NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------ tabelas tratadas
CREATE TABLE IF NOT EXISTS orgao (
    cnpj          char(14) PRIMARY KEY,
    razao_social  text NOT NULL,
    esfera_id     char(1),          -- F federal, E estadual, M municipal, D distrital
    poder_id      char(1),          -- E executivo, L legislativo, J judiciário
    atualizado_em timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS unidade (
    orgao_cnpj     char(14) NOT NULL REFERENCES orgao (cnpj),
    codigo         text     NOT NULL,
    nome           text,
    municipio_ibge char(7),
    municipio_nome text,
    uf             char(2),
    PRIMARY KEY (orgao_cnpj, codigo)
);

CREATE TABLE IF NOT EXISTS fornecedor (
    ni          text PRIMARY KEY,   -- CNPJ, CPF ou identificador estrangeiro
    nome        text,
    tipo_pessoa text                -- PJ, PF, PE
);

CREATE TABLE IF NOT EXISTS modalidade (
    id   smallint PRIMARY KEY,
    nome text NOT NULL
);

CREATE TABLE IF NOT EXISTS contratacao (
    numero_controle_pncp text PRIMARY KEY,
    orgao_cnpj           char(14) NOT NULL REFERENCES orgao (cnpj),
    unidade_codigo       text     NOT NULL,
    ano                  smallint,
    sequencial           integer,
    numero_compra        text,
    processo             text,
    modalidade_id        smallint REFERENCES modalidade (id),
    modo_disputa         text,
    amparo_legal         text,
    objeto               text,
    valor_estimado       numeric(18, 2),
    valor_homologado     numeric(18, 2),
    srp                  boolean,
    situacao             text,
    data_publicacao      timestamp,
    data_abertura        timestamp,
    data_encerramento    timestamp,
    link_origem          text,
    proposta_aberta      boolean NOT NULL DEFAULT false,
    atualizado_pncp      timestamp,
    FOREIGN KEY (orgao_cnpj, unidade_codigo) REFERENCES unidade (orgao_cnpj, codigo)
);

CREATE TABLE IF NOT EXISTS contrato (
    numero_controle_pncp   text PRIMARY KEY,
    numero_controle_compra text,      -- liga à contratacao (pode não estar carregada)
    orgao_cnpj             char(14) NOT NULL REFERENCES orgao (cnpj),
    unidade_codigo         text     NOT NULL,
    fornecedor_ni          text REFERENCES fornecedor (ni),
    numero_contrato        text,
    processo               text,
    tipo_contrato          text,
    categoria_processo     text,
    objeto                 text,
    valor_inicial          numeric(18, 2),
    valor_global           numeric(18, 2),
    valor_acumulado        numeric(18, 2),
    valor_parcela          numeric(18, 2),
    numero_parcelas        integer,
    data_assinatura        date,
    vigencia_inicio        date,
    vigencia_fim           date,
    data_publicacao        timestamp,
    atualizado_pncp        timestamp,
    FOREIGN KEY (orgao_cnpj, unidade_codigo) REFERENCES unidade (orgao_cnpj, codigo)
);

CREATE INDEX IF NOT EXISTS ix_unidade_municipio      ON unidade (uf, municipio_ibge);
CREATE INDEX IF NOT EXISTS ix_contratacao_orgao      ON contratacao (orgao_cnpj);
CREATE INDEX IF NOT EXISTS ix_contratacao_publicacao ON contratacao (data_publicacao);
CREATE INDEX IF NOT EXISTS ix_contratacao_aberta     ON contratacao (proposta_aberta) WHERE proposta_aberta;
CREATE INDEX IF NOT EXISTS ix_contrato_orgao         ON contrato (orgao_cnpj);
CREATE INDEX IF NOT EXISTS ix_contrato_fornecedor    ON contrato (fornecedor_ni);
CREATE INDEX IF NOT EXISTS ix_contrato_publicacao    ON contrato (data_publicacao);
CREATE INDEX IF NOT EXISTS ix_contrato_compra        ON contrato (numero_controle_compra);

-- ----------------------------------------------------------- controle do ETL
CREATE TABLE IF NOT EXISTS etl_execucao (
    id            serial PRIMARY KEY,
    etapa         text        NOT NULL,
    iniciado_em   timestamptz NOT NULL DEFAULT now(),
    finalizado_em timestamptz,
    registros     integer,
    detalhes      jsonb
);

-- ------------------------------------------------- views para o dashboard
CREATE OR REPLACE VIEW vw_contrato AS
SELECT c.*,
       o.razao_social AS orgao_nome,
       o.esfera_id,
       u.nome           AS unidade_nome,
       u.municipio_ibge,
       u.municipio_nome,
       u.uf,
       f.nome           AS fornecedor_nome,
       f.tipo_pessoa    AS fornecedor_tipo
FROM contrato c
JOIN orgao o   ON o.cnpj = c.orgao_cnpj
JOIN unidade u ON u.orgao_cnpj = c.orgao_cnpj AND u.codigo = c.unidade_codigo
LEFT JOIN fornecedor f ON f.ni = c.fornecedor_ni;

CREATE OR REPLACE VIEW vw_contratacao AS
SELECT ct.*,
       m.nome           AS modalidade_nome,
       o.razao_social   AS orgao_nome,
       o.esfera_id,
       u.nome           AS unidade_nome,
       u.municipio_ibge,
       u.municipio_nome,
       u.uf
FROM contratacao ct
JOIN orgao o   ON o.cnpj = ct.orgao_cnpj
JOIN unidade u ON u.orgao_cnpj = ct.orgao_cnpj AND u.codigo = ct.unidade_codigo
LEFT JOIN modalidade m ON m.id = ct.modalidade_id;

-- ------------------------------------------- indicador de valor atípico
-- Recalculado por `python -m etl.atipicos`. Não indica irregularidade: aponta valores fora do
-- padrão de contratos com objeto semelhante (ver PROJETO.md, seção 5).
CREATE TABLE IF NOT EXISTS contrato_indicador (
    numero_controle_pncp text PRIMARY KEY REFERENCES contrato (numero_controle_pncp) ON DELETE CASCADE,
    categoria            text NOT NULL,
    grupo                text NOT NULL,
    n_grupo              integer,
    mediana_grupo        numeric(18, 2),
    z_robusto            numeric(10, 3),
    razao_mediana        numeric(14, 3),
    nivel                text NOT NULL CHECK (nivel IN ('normal', 'acima', 'muito_acima', 'sem_base', 'nao_informado')),
    calculado_em         timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_indicador_nivel ON contrato_indicador (nivel);
CREATE INDEX IF NOT EXISTS ix_indicador_categoria ON contrato_indicador (categoria);

-- busca por texto sem diferenciar acentos
CREATE EXTENSION IF NOT EXISTS unaccent;


-- leitura para o usuário da API em produção (se existir)
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'govtrack_leitura') THEN
        GRANT SELECT ON contrato_indicador TO govtrack_leitura;
    END IF;
END $$;

-- ------------------------------------------------ itens e preços unitários
-- Itens das licitações (quantidade, unidade, preço estimado) e resultados (fornecedor e preço
-- unitário homologado), coletados por `python -m etl.itens` e carregados por `etl.carga_itens`.
CREATE TABLE IF NOT EXISTS item_compra (
    compra_id               text    NOT NULL,
    numero_item             integer NOT NULL,
    descricao               text,
    material_servico        char(1),          -- M material, S serviço
    unidade                 text,
    unidade_norm            text,
    quantidade              numeric(18, 4),
    valor_unitario_estimado numeric(18, 4),
    valor_total             numeric(18, 2),
    catalogo_codigo         text,
    ncm_nbs                 text,
    tem_resultado           boolean,
    PRIMARY KEY (compra_id, numero_item)
);

CREATE TABLE IF NOT EXISTS item_resultado (
    compra_id        text    NOT NULL,
    numero_item      integer NOT NULL,
    sequencial       integer NOT NULL,
    fornecedor_ni    text,
    fornecedor_nome  text,
    quantidade       numeric(18, 4),
    valor_unitario   numeric(18, 4),
    valor_total      numeric(18, 2),
    data_resultado   timestamp,
    situacao         text,
    PRIMARY KEY (compra_id, numero_item, sequencial),
    FOREIGN KEY (compra_id, numero_item) REFERENCES item_compra (compra_id, numero_item) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_item_resultado_fornecedor ON item_resultado (compra_id, fornecedor_ni);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'govtrack_leitura') THEN
        GRANT SELECT ON item_compra, item_resultado TO govtrack_leitura;
    END IF;
END $$;

-- indicador de preço unitário por item (python -m etl.precos)
CREATE TABLE IF NOT EXISTS item_preco_indicador (
    compra_id        text    NOT NULL,
    numero_item      integer NOT NULL,
    sequencial       integer NOT NULL,
    metodo           text    NOT NULL,           -- catalogo | descricao | -
    n_licitacoes     integer NOT NULL,
    mediana_unitaria numeric(18, 4),
    z_robusto        numeric(10, 3),
    razao_mediana    numeric(14, 3),
    nivel            text    NOT NULL CHECK (nivel IN ('normal', 'acima', 'muito_acima', 'sem_base')),
    calculado_em     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (compra_id, numero_item, sequencial),
    FOREIGN KEY (compra_id, numero_item, sequencial) REFERENCES item_resultado (compra_id, numero_item, sequencial) ON DELETE CASCADE
);
ALTER TABLE item_preco_indicador ADD COLUMN IF NOT EXISTS motivo text;

CREATE TABLE IF NOT EXISTS contrato_indicador_itens (
    numero_controle_pncp text PRIMARY KEY REFERENCES contrato (numero_controle_pncp) ON DELETE CASCADE,
    n_itens              integer NOT NULL,
    n_itens_comparados   integer NOT NULL,
    n_itens_acima        integer NOT NULL,
    nivel                text    NOT NULL,
    pior_razao           numeric(14, 3),
    calculado_em         timestamptz NOT NULL DEFAULT now()
);
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'govtrack_leitura') THEN
        GRANT SELECT ON item_preco_indicador, contrato_indicador_itens TO govtrack_leitura;
    END IF;
END $$;

-- Visão completa do contrato com os dois indicadores. O indicador "final" usa o preço unitário dos
-- itens quando há itens comparados; senão, o valor total (versão preliminar).
-- (DROP necessário porque colunas foram acrescentadas no meio da definição em versões anteriores)
DROP VIEW IF EXISTS vw_contrato_completo;
CREATE VIEW vw_contrato_completo AS
SELECT v.*,
       i.categoria,
       i.grupo         AS indicador_grupo,
       i.n_grupo       AS indicador_n_grupo,
       i.mediana_grupo AS indicador_mediana,
       i.z_robusto     AS indicador_z,
       i.razao_mediana AS indicador_razao,
       coalesce(i.nivel, 'sem_base') AS indicador_nivel,
       ii.n_itens            AS itens_n,
       ii.n_itens_comparados AS itens_comparados,
       ii.n_itens_acima      AS itens_acima,
       ii.nivel              AS itens_nivel,
       ii.pior_razao         AS itens_pior_razao,
       CASE WHEN coalesce(ii.n_itens_comparados, 0) > 0 THEN 'itens' ELSE 'valor' END AS final_base,
       CASE WHEN coalesce(ii.n_itens_comparados, 0) > 0 THEN ii.nivel ELSE coalesce(i.nivel, 'sem_base') END AS final_nivel,
       CASE WHEN coalesce(ii.n_itens_comparados, 0) > 0 THEN ii.pior_razao ELSE i.razao_mediana END AS final_razao
FROM vw_contrato v
LEFT JOIN contrato_indicador i ON i.numero_controle_pncp = v.numero_controle_pncp
LEFT JOIN contrato_indicador_itens ii ON ii.numero_controle_pncp = v.numero_controle_pncp;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'govtrack_leitura') THEN
        GRANT SELECT ON vw_contrato_completo TO govtrack_leitura;
    END IF;
END $$;
