from datetime import date

from rag.pncp import ClientePNCP, documentos_do_termo, janelas_mensais, parse_contrato

ITEM = {
    "numeroControlePNCP": "00394445000101-2-000010/2025",
    "orgaoEntidade": {"cnpj": "00394445000101", "razaoSocial": "Órgão"},
    "anoContrato": 2025,
    "sequencialContrato": 10,
    "numeroContratoEmpenho": "10/2025",
    "objetoContrato": "Serviço de vigilância",
    "nomeRazaoSocialFornecedor": "Segura Ltda",
    "valorGlobal": 120000.5,
    "dataAssinatura": "2025-02-01",
    "dataVigenciaInicio": "2025-02-01T00:00:00",
    "dataVigenciaFim": "2026-02-01T00:00:00",
}


class RespostaFalsa:
    def __init__(self, status=200, corpo=None, conteudo=b""):
        self.status_code, self._corpo, self.content = status, corpo, conteudo

    def json(self):
        return self._corpo

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class SessaoFalsa:
    def __init__(self, respostas):
        self.respostas = list(respostas)
        self.chamadas = []
        self.headers = {}

    def get(self, url, params=None, timeout=None):
        self.chamadas.append((url, params))
        return self.respostas.pop(0)


def test_parse_contrato_normaliza_datas():
    c = parse_contrato(ITEM)

    assert c.cnpj == "00394445000101"
    assert (c.ano, c.sequencial) == (2025, 10)
    assert c.vigencia_fim == "2026-02-01"


def test_janelas_mensais_cobrem_o_periodo_sem_buracos():
    janelas = list(janelas_mensais(date(2025, 1, 15), date(2025, 3, 10)))

    assert janelas == [
        (date(2025, 1, 15), date(2025, 1, 31)),
        (date(2025, 2, 1), date(2025, 2, 28)),
        (date(2025, 3, 1), date(2025, 3, 10)),
    ]


def test_listar_contratos_segue_paginas_restantes_e_trata_204():
    # Arrange: uma janela só, duas páginas
    sessao = SessaoFalsa([
        RespostaFalsa(corpo={"data": [ITEM], "paginasRestantes": 1}),
        RespostaFalsa(corpo={"data": [ITEM], "paginasRestantes": 0}),
    ])

    # Act
    contratos = list(ClientePNCP(sessao).listar_contratos("00394445000101", date(2025, 1, 1), date(2025, 1, 31)))

    # Assert
    assert len(contratos) == 2
    assert sessao.chamadas[0][1]["dataInicial"] == "20250101"
    assert sessao.chamadas[1][1]["pagina"] == 2


def test_listar_contratos_sem_conteudo():
    sessao = SessaoFalsa([RespostaFalsa(status=204)])

    assert list(ClientePNCP(sessao).listar_contratos("1", date(2025, 1, 1), date(2025, 1, 5))) == []


def test_listar_documentos_aceita_lista_ou_objeto():
    c = parse_contrato(ITEM)
    doc = {"sequencialDocumento": 1, "tipoDocumentoNome": "Contrato", "url": "u"}

    em_lista = ClientePNCP(SessaoFalsa([RespostaFalsa(corpo=[doc])])).listar_documentos(c)
    em_objeto = ClientePNCP(SessaoFalsa([RespostaFalsa(corpo={"documentos": [doc]})])).listar_documentos(c)

    assert em_lista == em_objeto == [doc]


def test_documentos_do_termo_prefere_tipo_contrato():
    docs = [{"tipoDocumentoNome": "Termo de Contrato"}, {"tipoDocumentoNome": "Edital"}]

    assert documentos_do_termo(docs) == [docs[0]]
    assert documentos_do_termo([docs[1]]) == [docs[1]]
