"""Avaliação do RAG com um conjunto de perguntas de resposta conhecida.

Cada linha do arquivo JSONL tem:
    {"pergunta": "...", "contrato_esperado": "<numeroControlePNCP>",
     "palavras_esperadas": ["10%", "rescisão"]}

Métricas:
- acerto@k: o contrato certo aparece entre os k trechos recuperados
- MRR: média de 1/posição do primeiro trecho do contrato certo
- resposta_correta: a resposta tem todas as palavras esperadas
- citacao_correta: a resposta cita pelo menos um trecho do contrato certo

Uso:
    python -m rag.avaliacao eval/perguntas.jsonl --k 8 --saida data/avaliacao.json
"""
from __future__ import annotations

import argparse
import json
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path

from rag.respostas import responder


@dataclass(frozen=True)
class CasoAvaliacao:
    pergunta: str
    contrato_esperado: str
    palavras_esperadas: tuple[str, ...] = ()


@dataclass
class ResultadoCaso:
    pergunta: str
    posicao: int | None  # posição (1..k) do primeiro trecho do contrato certo
    resposta_correta: bool
    citacao_correta: bool
    resposta: str


def carregar_casos(caminho: Path) -> list[CasoAvaliacao]:
    casos = []
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        if linha.strip():
            d = json.loads(linha)
            casos.append(CasoAvaliacao(d["pergunta"], d["contrato_esperado"], tuple(d.get("palavras_esperadas", []))))
    return casos


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")


def avaliar_caso(caso: CasoAvaliacao, indice, embedder, gerador, k: int) -> ResultadoCaso:
    resposta = responder(caso.pergunta, indice, embedder, gerador, k=k)
    posicao = next(
        (i for i, r in enumerate(resposta.fontes, start=1) if r.numero_controle == caso.contrato_esperado), None
    )
    texto = _sem_acento(resposta.texto)
    return ResultadoCaso(
        pergunta=caso.pergunta,
        posicao=posicao,
        resposta_correta=all(_sem_acento(p) in texto for p in caso.palavras_esperadas),
        citacao_correta=any(r.numero_controle == caso.contrato_esperado for r in resposta.fontes_citadas),
        resposta=resposta.texto,
    )


def resumir(resultados: list[ResultadoCaso], k: int) -> dict:
    n = len(resultados) or 1
    return {
        "casos": len(resultados),
        f"acerto@{k}": sum(r.posicao is not None for r in resultados) / n,
        "mrr": sum(1 / r.posicao for r in resultados if r.posicao) / n,
        "resposta_correta": sum(r.resposta_correta for r in resultados) / n,
        "citacao_correta": sum(r.citacao_correta for r in resultados) / n,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Avalia o RAG de contratos.")
    parser.add_argument("perguntas", type=Path)
    parser.add_argument("--k", type=int, default=8)
    parser.add_argument("--saida", type=Path, default=Path("data/avaliacao.json"))
    args = parser.parse_args()

    import config
    from rag.gemini import GeminiEmbedder, GeminiGerador
    from rag.indice import IndiceContratos

    indice, embedder, gerador = IndiceContratos(config.CHROMA_PATH), GeminiEmbedder(), GeminiGerador()
    resultados = [avaliar_caso(c, indice, embedder, gerador, args.k) for c in carregar_casos(args.perguntas)]
    resumo = resumir(resultados, args.k)

    args.saida.parent.mkdir(parents=True, exist_ok=True)
    args.saida.write_text(
        json.dumps({"resumo": resumo, "casos": [asdict(r) for r in resultados]}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    for nome, valor in resumo.items():
        print(f"{nome:>18}: {valor:.2%}" if isinstance(valor, float) else f"{nome:>18}: {valor}")


if __name__ == "__main__":
    main()
