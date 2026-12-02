"""Relatório de análise gerado pelo Gemini (SDK google-genai)."""
from google import genai

import config

PROMPT_RELATORIO = """Você é um especialista em auditoria pública e ciência de dados.
Analise o resumo estatístico de contratos governamentais abaixo.
Seja direto: aponte anomalias, tendências, riscos e sugestões. Use Markdown.
Não invente números que não estejam no resumo.

DADOS:
{resumo}
"""


def analisar_com_ia(resumo_texto: str) -> str:
    if not config.GEMINI_API_KEY:
        return "❌ Defina GEMINI_API_KEY no arquivo .env para usar a análise por IA."
    try:
        cliente = genai.Client(api_key=config.GEMINI_API_KEY)
        resposta = cliente.models.generate_content(
            model=config.GEMINI_MODEL,
            contents=PROMPT_RELATORIO.format(resumo=resumo_texto),
        )
        return resposta.text or "A IA não retornou texto."
    except Exception as erro:  # erro de rede, cota ou modelo
        return f"❌ Erro na IA: {erro}"
