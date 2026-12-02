-- Banco e tabela usados pela coleta e pelo dashboard.
CREATE DATABASE IF NOT EXISTS db_contratos
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE db_contratos;

CREATE TABLE IF NOT EXISTS tb_contratos (
    id                 BIGINT PRIMARY KEY,
    numero             VARCHAR(50),
    objeto             TEXT,
    numeroProcesso     VARCHAR(100),
    fundamentoLegal    VARCHAR(255),
    situacaoContrato   VARCHAR(100),
    modalidadeCompra   VARCHAR(100),
    dataAssinatura     DATE,
    dataInicioVigencia DATE,
    dataFimVigencia    DATE,
    atualizadoEm       TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_fim_vigencia (dataFimVigencia),
    INDEX idx_assinatura (dataAssinatura)
);

-- ---------------------------------------------------------------------------
-- RAG: contratos completos do PNCP e cláusulas extraídas pelo modelo
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_contratos_pncp (
    numeroControlePNCP VARCHAR(60) PRIMARY KEY,
    cnpjOrgao          CHAR(14) NOT NULL,
    anoContrato        INT NOT NULL,
    sequencialContrato INT NOT NULL,
    numero             VARCHAR(100),
    objeto             TEXT,
    fornecedor         VARCHAR(255),
    valorGlobal        DECIMAL(18, 2),
    dataAssinatura     DATE,
    dataVigenciaInicio DATE,
    dataVigenciaFim    DATE,
    indexado           BOOLEAN NOT NULL DEFAULT FALSE,
    atualizadoEm       TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_pncp_fim_vigencia (dataVigenciaFim)
);

CREATE TABLE IF NOT EXISTS tb_clausulas (
    numeroControlePNCP          VARCHAR(60) PRIMARY KEY,
    multa_rescisao_percentual   DECIMAL(6, 2),
    multa_rescisao_trecho       TEXT,
    multa_atraso_percentual_dia DECIMAL(6, 3),
    multa_atraso_trecho         TEXT,
    indice_reajuste             VARCHAR(60),
    indice_reajuste_trecho      TEXT,
    garantia_percentual         DECIMAL(6, 2),
    garantia_trecho             TEXT,
    prazo_vigencia_meses        INT,
    permite_prorrogacao         BOOLEAN,
    prorrogacao_trecho          TEXT,
    extraidoEm                  TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (numeroControlePNCP) REFERENCES tb_contratos_pncp (numeroControlePNCP)
);
