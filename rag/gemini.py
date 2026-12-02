"""Integração com o Gemini: embeddings, geração de texto e saída estruturada.

As outras partes do RAG dependem só dos protocolos abaixo, então os testes
usam implementações falsas e não precisam de chave de API.
"""
from __future__ import annotations

import math
from typing import Protocol, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

import config

M = TypeVar("M", bound=BaseModel)
LOTE_EMBEDDINGS = 100


class Embedder(Protocol):
    def embed_documentos(self, textos: list[str]) -> list[list[float]]: ...
    def embed_consulta(self, texto: str) -> list[float]: ...


class Gerador(Protocol):
    def gerar(self, prompt: str) -> str: ...
    def gerar_estruturado(self, prompt: str, esquema: type[M]) -> M: ...


def _normalizar(vetor: list[float]) -> list[float]:
    # Recomendação do Google para embeddings com dimensão reduzida: normalizar antes de comparar.
    norma = math.sqrt(sum(v * v for v in vetor)) or 1.0
    return [v / norma for v in vetor]


def _cliente() -> genai.Client:
    if not config.GEMINI_API_KEY:
        raise RuntimeError("Defina GEMINI_API_KEY no arquivo .env (veja .env.example).")
    return genai.Client(api_key=config.GEMINI_API_KEY)


class GeminiEmbedder:
    def __init__(self, modelo: str | None = None, dimensao: int | None = None):
        self.cliente = _cliente()
        self.modelo = modelo or config.GEMINI_EMBEDDING_MODEL
        self.dimensao = dimensao or config.EMBEDDING_DIM

    def _embed(self, textos: list[str], tarefa: str) -> list[list[float]]:
        vetores: list[list[float]] = []
        for i in range(0, len(textos), LOTE_EMBEDDINGS):
            resposta = self.cliente.models.embed_content(
                model=self.modelo,
                contents=textos[i : i + LOTE_EMBEDDINGS],
                config=types.EmbedContentConfig(task_type=tarefa, output_dimensionality=self.dimensao),
            )
            vetores.extend(_normalizar(list(e.values)) for e in resposta.embeddings)
        return vetores

    def embed_documentos(self, textos: list[str]) -> list[list[float]]:
        return self._embed(textos, "RETRIEVAL_DOCUMENT")

    def embed_consulta(self, texto: str) -> list[float]:
        return self._embed([texto], "RETRIEVAL_QUERY")[0]


class GeminiGerador:
    def __init__(self, modelo: str | None = None):
        self.cliente = _cliente()
        self.modelo = modelo or config.GEMINI_MODEL

    def gerar(self, prompt: str) -> str:
        resposta = self.cliente.models.generate_content(
            model=self.modelo,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.1),
        )
        return resposta.text or ""

    def gerar_estruturado(self, prompt: str, esquema: type[M]) -> M:
        resposta = self.cliente.models.generate_content(
            model=self.modelo,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0,
                response_mime_type="application/json",
                response_schema=esquema,
            ),
        )
        if isinstance(resposta.parsed, esquema):
            return resposta.parsed
        return esquema.model_validate_json(resposta.text or "{}")
