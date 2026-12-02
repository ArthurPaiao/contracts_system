from rag.chunking import PREAMBULO, dividir_por_clausula
from rag.pdf_texto import extrair_paginas, tem_texto
from tests.fakes import pdf_com_texto


def test_divide_por_clausula_com_preambulo_e_paginas():
    # Arrange
    paginas = [
        "CONTRATO Nº 1/2025\nPartes: Ministério e Empresa X.\nCLÁUSULA PRIMEIRA - DO OBJETO\nLimpeza predial.",
        "CLÁUSULA SEGUNDA - DAS SANÇÕES\nMulta de 10% sobre o valor total em caso de rescisão.",
    ]

    # Act
    trechos = dividir_por_clausula(paginas)

    # Assert
    assert [t.clausula for t in trechos] == [
        PREAMBULO,
        "CLÁUSULA PRIMEIRA - DO OBJETO",
        "CLÁUSULA SEGUNDA - DAS SANÇÕES",
    ]
    assert trechos[1].pagina_inicial == 1
    assert trechos[2].pagina_inicial == 2
    assert "10%" in trechos[2].texto


def test_clausula_citada_no_meio_da_frase_nao_corta_o_texto():
    paginas = ["CLÁUSULA TERCEIRA - DO PAGAMENTO\nO pagamento segue o disposto na\nCláusula Segunda deste contrato."]

    trechos = dividir_por_clausula(paginas)

    assert len(trechos) == 1


def test_clausula_longa_vira_janelas_com_sobreposicao():
    paginas = ["CLÁUSULA PRIMEIRA - DO OBJETO\n" + ("palavra " * 1000)]

    trechos = dividir_por_clausula(paginas, max_chars=1000, sobreposicao=100)

    assert len(trechos) > 1
    assert all(len(t.texto) <= 1000 for t in trechos)
    assert all(t.clausula == "CLÁUSULA PRIMEIRA - DO OBJETO" for t in trechos)
    assert [t.ordem for t in trechos] == list(range(len(trechos)))


def test_texto_vazio_nao_gera_trechos():
    assert dividir_por_clausula(["", "  "]) == []


def test_extrai_texto_de_pdf_por_pagina():
    pdf = pdf_com_texto([["CLAUSULA PRIMEIRA - DO OBJETO", "Limpeza"], ["Segunda pagina"]])

    paginas = extrair_paginas(pdf)

    assert len(paginas) == 2
    assert "CLAUSULA PRIMEIRA" in paginas[0]
    assert "Segunda pagina" in paginas[1]


def test_tem_texto_detecta_pdf_escaneado():
    assert not tem_texto(["", ""])
    assert tem_texto(["x" * 300])
