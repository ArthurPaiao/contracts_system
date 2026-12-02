from datetime import date
from pathlib import Path

import chromadb
import pytest

from rag.avaliacao import CasoAvaliacao, avaliar_caso, resumir
from rag.banco import CAMPOS_CLAUSULAS, linha_clausulas
from rag.chunking import dividir_por_clausula
from rag.extracao import ClausulasContrato, extrair_clausulas
from rag.indice import IndiceContratos
from rag.ingestao import ingerir
from rag.respostas import SEM_RESPOSTA, citacoes, responder
from tests.fakes import EmbedderFalso, GeradorFalso, contrato, pdf_com_texto

TEXTO_LIMPEZA = [
    "CLÁUSULA PRIMEIRA - DO OBJETO\nPrestação de serviço de limpeza predial.",
    "CLÁUSULA DÉCIMA - DAS SANÇÕES\nEm caso de rescisão, multa de 10% sobre o valor total do contrato.",
]
TEXTO_VIGILANCIA = [
    "CLÁUSULA PRIMEIRA - DO OBJETO\nServiço de vigilância armada.",
    "CLÁUSULA OITAVA - DO REAJUSTE\nReajuste anual pelo IPCA.",
]


@pytest.fixture
def indice():
    cliente = chromadb.EphemeralClient()
    for nome in [c.name for c in cliente.list_collections()]:
        cliente.delete_collection(nome)
    return IndiceContratos(cliente=cliente)


def _indexar(indice, c, paginas):
    trechos = dividir_por_clausula(paginas)
    indice.adicionar(c, trechos, EmbedderFalso().embed_documentos([t.texto for t in trechos]))


def test_busca_traz_o_trecho_certo_e_respeita_filtro_de_vigencia(indice):
    # Arrange
    limpeza = contrato("A-1/2025", vigencia_fim="2025-06-30")
    vigilancia = contrato("B-2/2025", vigencia_fim="2027-01-31")
    _indexar(indice, limpeza, TEXTO_LIMPEZA)
    _indexar(indice, vigilancia, TEXTO_VIGILANCIA)
    consulta = EmbedderFalso().embed_consulta("multa por rescisão")

    # Act
    todos = indice.buscar(consulta, k=1)
    vigentes = indice.buscar(consulta, k=4, vigente_em=date(2026, 1, 1))

    # Assert
    assert todos[0].numero_controle == "A-1/2025"
    assert "DAS SANÇÕES" in todos[0].metadados["clausula"]
    assert {r.numero_controle for r in vigentes} == {"B-2/2025"}


def test_reindexar_substitui_trechos_antigos(indice):
    c = contrato("A-1/2025")
    _indexar(indice, c, TEXTO_LIMPEZA)
    _indexar(indice, c, TEXTO_LIMPEZA[:1])

    assert indice.total() == 1
    assert indice.contem("A-1/2025")


def test_responder_monta_prompt_com_fontes_e_le_citacoes(indice):
    _indexar(indice, contrato("A-1/2025"), TEXTO_LIMPEZA)
    gerador = GeradorFalso("A multa é de 10% [1].")

    resposta = responder("qual a multa por rescisão?", indice, EmbedderFalso(), gerador, k=2)

    assert "[1] Contrato 1/2025, Empresa X Ltda (A-1/2025)" in gerador.ultimo_prompt
    assert "pág." in gerador.ultimo_prompt
    assert resposta.fontes_citadas == [resposta.fontes[0]]


def test_responder_sem_indice_nao_chama_o_modelo(indice):
    gerador = GeradorFalso()

    resposta = responder("qualquer coisa", indice, EmbedderFalso(), gerador)

    assert resposta.texto == SEM_RESPOSTA
    assert gerador.ultimo_prompt is None


def test_citacoes_aceita_varios_formatos():
    assert citacoes("a [1], b [2, 3] e c [4][5]. Ano [2025] conta também.") == {1, 2, 3, 4, 5, 2025}


def test_avaliacao_calcula_acerto_mrr_e_citacao(indice):
    _indexar(indice, contrato("A-1/2025"), TEXTO_LIMPEZA)
    _indexar(indice, contrato("B-2/2025"), TEXTO_VIGILANCIA)
    caso = CasoAvaliacao("multa por rescisão do contrato de limpeza", "A-1/2025", ("10%",))

    resultado = avaliar_caso(caso, indice, EmbedderFalso(), GeradorFalso("Multa de 10% [1]."), k=3)
    resumo = resumir([resultado], k=3)

    assert resultado.posicao == 1
    assert resumo["acerto@3"] == 1.0
    assert resumo["mrr"] == 1.0
    assert resumo["resposta_correta"] == 1.0
    assert resumo["citacao_correta"] == 1.0


def test_extracao_envia_paginas_numeradas_ao_modelo():
    esperado = ClausulasContrato(multa_rescisao_percentual=10, indice_reajuste="IPCA")
    gerador = GeradorFalso(estruturado=esperado)

    resultado = extrair_clausulas(TEXTO_LIMPEZA, gerador)

    assert resultado == esperado
    assert "[página 2]" in gerador.ultimo_prompt


def test_linha_de_clausulas_segue_ordem_das_colunas():
    linha = linha_clausulas("A-1", ClausulasContrato(multa_rescisao_percentual=10, permite_prorrogacao=True))

    assert linha[0] == "A-1"
    assert len(linha) == len(CAMPOS_CLAUSULAS) + 1
    assert linha[1 + CAMPOS_CLAUSULAS.index("multa_rescisao_percentual")] == 10


class ClientePNCPFalso:
    def __init__(self, pdfs):
        self.pdfs = pdfs  # numero_controle -> bytes do PDF (ou None para sem documento)

    def listar_documentos(self, c):
        pdf = self.pdfs.get(c.numero_controle)
        return [{"sequencialDocumento": 1, "tipoDocumentoNome": "Contrato", "url": c.numero_controle}] if pdf else []

    def baixar_documento(self, documento):
        return self.pdfs[documento["url"]]


class BancoFalso:
    def __init__(self):
        self.contratos, self.clausulas = {}, {}

    def salvar_contrato(self, c, indexado):
        self.contratos[c.numero_controle] = indexado

    def salvar_clausulas(self, numero_controle, clausulas):
        self.clausulas[numero_controle] = clausulas


def test_ingestao_ponta_a_ponta(indice, tmp_path: Path):
    # Arrange
    pdf = pdf_com_texto([
        ["CLAUSULA PRIMEIRA - DO OBJETO", "Servico de limpeza predial " * 4],
        ["CLAUSULA DECIMA - DAS SANCOES", "Multa de 10% em caso de rescisao " * 4],
    ])
    escaneado = pdf_com_texto([[""]])
    cliente = ClientePNCPFalso({"A": pdf, "B": escaneado, "C": None})
    banco = BancoFalso()
    contratos = [contrato("A"), contrato("B"), contrato("C")]

    # Act
    rel = ingerir(contratos, cliente, indice, EmbedderFalso(), tmp_path, banco=banco, gerador=GeradorFalso())
    de_novo = ingerir([contrato("A")], cliente, indice, EmbedderFalso(), tmp_path)

    # Assert
    assert (rel.indexados, rel.sem_texto, rel.sem_documento) == (1, 1, 1)
    assert rel.trechos == 2 and rel.erros == []
    assert banco.contratos == {"A": True, "B": False, "C": False}
    assert set(banco.clausulas) == {"A"}
    assert de_novo.ja_indexados == 1
    assert (tmp_path / "A_1.pdf").exists()
