"""Extração de texto de PDFs, página a página."""
import io
import re

from pypdf import PdfReader


def extrair_paginas(pdf_bytes: bytes) -> list[str]:
    """Texto de cada página. PDFs escaneados (só imagem) voltam com páginas vazias."""
    leitor = PdfReader(io.BytesIO(pdf_bytes))
    return [_limpar(pagina.extract_text() or "") for pagina in leitor.pages]


def _limpar(texto: str) -> str:
    texto = texto.replace("\x00", "")
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    return texto.strip()


def tem_texto(paginas: list[str], minimo_caracteres: int = 200) -> bool:
    return sum(len(p) for p in paginas) >= minimo_caracteres
