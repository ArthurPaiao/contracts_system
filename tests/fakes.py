"""Implementações falsas para testar o RAG sem chave de API nem rede."""
import hashlib
import math
import re

from rag.pncp import ContratoPNCP

DIM = 64


def _vetor(texto: str) -> list[float]:
    v = [0.0] * DIM
    for palavra in re.findall(r"\w+", texto.lower()):
        v[int(hashlib.md5(palavra.encode()).hexdigest(), 16) % DIM] += 1.0
    norma = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / norma for x in v]


class EmbedderFalso:
    def embed_documentos(self, textos):
        return [_vetor(t) for t in textos]

    def embed_consulta(self, texto):
        return _vetor(texto)


class GeradorFalso:
    """Responde citando o primeiro trecho; guarda o último prompt para inspeção."""

    def __init__(self, resposta="Segundo o contrato, a multa é de 10% [1].", estruturado=None):
        self.resposta = resposta
        self.estruturado = estruturado
        self.ultimo_prompt = None

    def gerar(self, prompt):
        self.ultimo_prompt = prompt
        return self.resposta

    def gerar_estruturado(self, prompt, esquema):
        self.ultimo_prompt = prompt
        return self.estruturado or esquema()


def contrato(numero_controle="00000000000191-2-000001/2025", vigencia_fim="2026-12-31", **extra):
    dados = dict(
        numero_controle=numero_controle, cnpj="00000000000191", ano=2025, sequencial=1,
        numero="1/2025", objeto="Serviço de limpeza", fornecedor="Empresa X Ltda",
        valor_global=1000.0, data_assinatura="2025-01-10", vigencia_inicio="2025-01-10",
        vigencia_fim=vigencia_fim,
    )
    dados.update(extra)
    return ContratoPNCP(**dados)


def pdf_com_texto(paginas: list[list[str]]) -> bytes:
    """Gera um PDF simples (Helvetica) com as linhas de cada página."""
    objetos = ["<< /Type /Catalog /Pages 2 0 R >>", None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for linhas in paginas:
        conteudo = "BT /F1 11 Tf 50 780 Td 14 TL " + " ".join(
            "(" + l.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ") '" for l in linhas
        ) + " ET"
        conteudo_bytes = conteudo.encode("latin-1")
        objetos.append(f"<< /Length {len(conteudo_bytes)} >>\nstream\n{conteudo}\nendstream")
        stream_id = len(objetos)
        objetos.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {stream_id} 0 R >>"
        )
        kids.append(f"{len(objetos)} 0 R")
    objetos[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"

    saida = b"%PDF-1.4\n"
    offsets = []
    for i, obj in enumerate(objetos, start=1):
        offsets.append(len(saida))
        saida += f"{i} 0 obj\n{obj}\nendobj\n".encode("latin-1")
    xref = len(saida)
    saida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
    saida += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    saida += f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return saida
