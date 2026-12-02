"""Divide o texto de um contrato em trechos, respeitando as cláusulas.

Cada trecho guarda o título da cláusula e as páginas de origem, para a
resposta poder citar "CLÁUSULA DÉCIMA - DAS SANÇÕES, pág. 7".
"""
from __future__ import annotations

import bisect
import re
from dataclasses import dataclass

# Linha que começa com "CLÁUSULA" em maiúsculas (com ou sem acento). Exigir maiúsculas
# evita cortar o texto quando uma linha quebrada começa com "Cláusula" no meio da frase.
CLAUSULA_RE = re.compile(r"^[ \t]*(CL[ÁA]USULA\b[^\n]{0,150})", re.MULTILINE)
PREAMBULO = "Preâmbulo"


@dataclass(frozen=True)
class Trecho:
    ordem: int
    clausula: str
    texto: str
    pagina_inicial: int
    pagina_final: int


def _juntar_paginas(paginas: list[str]) -> tuple[str, list[int]]:
    """Concatena as páginas e devolve o offset de início de cada uma."""
    partes, inicios, posicao = [], [], 0
    for texto in paginas:
        inicios.append(posicao)
        partes.append(texto)
        posicao += len(texto) + 2  # "\n\n" entre páginas
    return "\n\n".join(partes), inicios


def _pagina_de(offset: int, inicios: list[int]) -> int:
    return bisect.bisect_right(inicios, offset)  # páginas numeradas a partir de 1


def _janelas(inicio: int, fim: int, max_chars: int, sobreposicao: int):
    if fim - inicio <= max_chars:
        yield inicio, fim
        return
    passo = max_chars - sobreposicao
    atual = inicio
    while atual < fim:
        yield atual, min(atual + max_chars, fim)
        if atual + max_chars >= fim:
            break
        atual += passo


def dividir_por_clausula(paginas: list[str], max_chars: int = 2500, sobreposicao: int = 300) -> list[Trecho]:
    if sobreposicao >= max_chars:
        raise ValueError("sobreposicao precisa ser menor que max_chars")

    texto, inicios = _juntar_paginas(paginas)
    if not texto.strip():
        return []

    marcas = [(m.start(), " ".join(m.group(1).split())) for m in CLAUSULA_RE.finditer(texto)]
    secoes = []
    if not marcas or marcas[0][0] > 0:
        secoes.append((0, marcas[0][0] if marcas else len(texto), PREAMBULO))
    for i, (inicio, titulo) in enumerate(marcas):
        fim = marcas[i + 1][0] if i + 1 < len(marcas) else len(texto)
        secoes.append((inicio, fim, titulo))

    trechos = []
    for inicio, fim, titulo in secoes:
        for a, b in _janelas(inicio, fim, max_chars, sobreposicao):
            conteudo = texto[a:b].strip()
            if not conteudo:
                continue
            trechos.append(
                Trecho(
                    ordem=len(trechos),
                    clausula=titulo,
                    texto=conteudo,
                    pagina_inicial=_pagina_de(a, inicios),
                    pagina_final=_pagina_de(max(a, b - 1), inicios),
                )
            )
    return trechos
