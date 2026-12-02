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
