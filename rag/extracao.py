"""Extração estruturada de cláusulas: o modelo lê o contrato e preenche campos fixos.

O resultado vai para o MySQL e vira filtro no dashboard
(ex.: "contratos com multa por rescisão acima de 10%").
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from rag.gemini import Gerador

LIMITE_CARACTERES = 200_000  # contratos muito longos são cortados para caber no contexto

PROMPT_EXTRACAO = """Você é um analista de contratos públicos.
Leia o contrato abaixo e preencha os campos pedidos.
Use null quando a informação não estiver no texto. Não deduza valores.
Percentuais são números de 0 a 100 (ex.: "multa de 10%" -> 10).
Em cada campo *_trecho, copie a frase do contrato que justifica o valor.

CONTRATO:
{texto}
"""


class ClausulasContrato(BaseModel):
    multa_rescisao_percentual: float | None = Field(None, description="Multa por rescisão/inexecução total, em %")
    multa_rescisao_trecho: str | None = None
    multa_atraso_percentual_dia: float | None = Field(None, description="Multa moratória por dia de atraso, em %")
    multa_atraso_trecho: str | None = None
    indice_reajuste: str | None = Field(None, description="Índice de reajuste, ex.: IPCA, IGP-M, IST")
    indice_reajuste_trecho: str | None = None
    garantia_percentual: float | None = Field(None, description="Garantia contratual, em % do valor")
    garantia_trecho: str | None = None
    prazo_vigencia_meses: int | None = Field(None, description="Prazo de vigência inicial, em meses")
    permite_prorrogacao: bool | None = None
    prorrogacao_trecho: str | None = None


def extrair_clausulas(paginas: list[str], gerador: Gerador) -> ClausulasContrato:
    texto = "\n\n".join(f"[página {i}]\n{p}" for i, p in enumerate(paginas, start=1))
    return gerador.gerar_estruturado(PROMPT_EXTRACAO.format(texto=texto[:LIMITE_CARACTERES]), ClausulasContrato)
