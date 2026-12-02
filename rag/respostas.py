"""Responde perguntas sobre os contratos usando só os trechos recuperados, com citação."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from rag.gemini import Embedder, Gerador
from rag.indice import IndiceContratos, Resultado

SEM_RESPOSTA = "Não encontrei essa informação nos contratos indexados."

PROMPT_RESPOSTA = """Você responde perguntas sobre contratos públicos brasileiros.
Use SOMENTE os trechos numerados abaixo. Regras:
- Cite a fonte de cada afirmação com o número do trecho entre colchetes, por exemplo [2].
- Se os trechos não trouxerem a resposta, responda exatamente: "{sem_resposta}"
- Não invente valores, percentuais, datas ou nomes.
- Responda em português, de forma direta.

TRECHOS:
{contexto}

PERGUNTA: {pergunta}
"""


@dataclass(frozen=True)
class Resposta:
    texto: str
    fontes: list[Resultado]

    @property
    def fontes_citadas(self) -> list[Resultado]:
        return [self.fontes[i - 1] for i in sorted(citacoes(self.texto)) if 1 <= i <= len(self.fontes)]


def citacoes(texto: str) -> set[int]:
    """Números citados como [1], [2, 3] ou [1][4]."""
    numeros = set()
    for grupo in re.findall(r"\[(\d+(?:\s*,\s*\d+)*)\]", texto):
        numeros.update(int(n) for n in grupo.split(","))
    return numeros


def descrever_fonte(r: Resultado) -> str:
    m = r.metadados
    paginas = (
        f"pág. {m['pagina_inicial']}"
        if m["pagina_inicial"] == m["pagina_final"]
        else f"págs. {m['pagina_inicial']}-{m['pagina_final']}"
    )
    numero = f"Contrato {m['numero']}" if m.get("numero") else "Contrato"
    fornecedor = f", {m['fornecedor']}" if m.get("fornecedor") else ""
    return f"{numero}{fornecedor} ({m['numero_controle']}), {m['clausula']}, {paginas}"


def montar_contexto(resultados: list[Resultado]) -> str:
    return "\n\n".join(f"[{i}] {descrever_fonte(r)}\n{r.texto}" for i, r in enumerate(resultados, start=1))


def responder(
    pergunta: str,
    indice: IndiceContratos,
    embedder: Embedder,
    gerador: Gerador,
    k: int = 8,
    cnpj: str | None = None,
    vigente_em: date | None = None,
) -> Resposta:
    resultados = indice.buscar(embedder.embed_consulta(pergunta), k=k, cnpj=cnpj, vigente_em=vigente_em)
    if not resultados:
        return Resposta(SEM_RESPOSTA, [])
    prompt = PROMPT_RESPOSTA.format(
        sem_resposta=SEM_RESPOSTA, contexto=montar_contexto(resultados), pergunta=pergunta
    )
    return Resposta(gerador.gerar(prompt).strip(), resultados)
