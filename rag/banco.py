"""Gravação no MySQL dos contratos do PNCP e das cláusulas extraídas."""
from __future__ import annotations

import mysql.connector

import config
from rag.extracao import ClausulasContrato
from rag.pncp import ContratoPNCP

UPSERT_CONTRATO = """
INSERT INTO tb_contratos_pncp (
    numeroControlePNCP, cnpjOrgao, anoContrato, sequencialContrato, numero, objeto,
    fornecedor, valorGlobal, dataAssinatura, dataVigenciaInicio, dataVigenciaFim, indexado
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
    numero = VALUES(numero), objeto = VALUES(objeto), fornecedor = VALUES(fornecedor),
    valorGlobal = VALUES(valorGlobal), dataAssinatura = VALUES(dataAssinatura),
    dataVigenciaInicio = VALUES(dataVigenciaInicio), dataVigenciaFim = VALUES(dataVigenciaFim),
    indexado = VALUES(indexado)
"""

CAMPOS_CLAUSULAS = list(ClausulasContrato.model_fields)
UPSERT_CLAUSULAS = f"""
INSERT INTO tb_clausulas (numeroControlePNCP, {", ".join(CAMPOS_CLAUSULAS)})
VALUES (%s, {", ".join(["%s"] * len(CAMPOS_CLAUSULAS))})
ON DUPLICATE KEY UPDATE {", ".join(f"{c} = VALUES({c})" for c in CAMPOS_CLAUSULAS)}
"""


def linha_contrato(contrato: ContratoPNCP, indexado: bool) -> tuple:
    return (
        contrato.numero_controle, contrato.cnpj, contrato.ano, contrato.sequencial, contrato.numero,
        contrato.objeto, contrato.fornecedor, contrato.valor_global, contrato.data_assinatura,
        contrato.vigencia_inicio, contrato.vigencia_fim, indexado,
    )


def linha_clausulas(numero_controle: str, clausulas: ClausulasContrato) -> tuple:
    return (numero_controle, *[getattr(clausulas, c) for c in CAMPOS_CLAUSULAS])


class BancoRAG:
    def __init__(self):
        self.cnx = mysql.connector.connect(**config.DB_CONFIG)

    def salvar_contrato(self, contrato: ContratoPNCP, indexado: bool) -> None:
        with self.cnx.cursor() as cursor:
            cursor.execute(UPSERT_CONTRATO, linha_contrato(contrato, indexado))
        self.cnx.commit()

    def salvar_clausulas(self, numero_controle: str, clausulas: ClausulasContrato) -> None:
        with self.cnx.cursor() as cursor:
            cursor.execute(UPSERT_CLAUSULAS, linha_clausulas(numero_controle, clausulas))
        self.cnx.commit()

    def fechar(self) -> None:
        if self.cnx.is_connected():
            self.cnx.close()
