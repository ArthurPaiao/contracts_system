"""Pipeline de ingestão: PNCP -> PDFs -> texto -> trechos -> embeddings -> Chroma (+ MySQL).

Uso:
    python -m rag.ingestao --de 2025-01-01 --ate 2025-03-31 --limite 50 --extrair
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import config
from rag.chunking import dividir_por_clausula
from rag.extracao import extrair_clausulas
from rag.pdf_texto import extrair_paginas, tem_texto
from rag.pncp import ClientePNCP, ContratoPNCP, documentos_do_termo


@dataclass
class Relatorio:
    contratos: int = 0
    indexados: int = 0
    trechos: int = 0
    ja_indexados: int = 0
    sem_documento: int = 0
    sem_texto: int = 0
    clausulas_extraidas: int = 0
    erros: list[str] = field(default_factory=list)


def _nome_cache(contrato: ContratoPNCP, documento: dict) -> str:
    seguro = contrato.numero_controle.replace("/", "_")
    return f"{seguro}_{documento.get('sequencialDocumento', 0)}.pdf"


def baixar_paginas(cliente: ClientePNCP, contrato: ContratoPNCP, pasta_cache: Path) -> list[str]:
    """Texto de todos os arquivos do termo de contrato, usando cache em disco."""
    paginas: list[str] = []
    for documento in documentos_do_termo(cliente.listar_documentos(contrato)):
        caminho = pasta_cache / _nome_cache(contrato, documento)
        if not caminho.exists():
            caminho.write_bytes(cliente.baixar_documento(documento))
        conteudo = caminho.read_bytes()
        if not conteudo.startswith(b"%PDF"):
            continue  # só PDFs; outros formatos ficam de fora nesta versão
        paginas.extend(extrair_paginas(conteudo))
    return paginas


def ingerir(
    contratos,
    cliente: ClientePNCP,
    indice,
    embedder,
    pasta_cache: Path,
    banco=None,
    gerador=None,
    reindexar: bool = False,
) -> Relatorio:
    pasta_cache.mkdir(parents=True, exist_ok=True)
    rel = Relatorio()
    for contrato in contratos:
        rel.contratos += 1
        if not reindexar and indice.contem(contrato.numero_controle):
            rel.ja_indexados += 1
            continue
        try:
            paginas = baixar_paginas(cliente, contrato, pasta_cache)
            if not paginas:
                rel.sem_documento += 1
                indexado = False
            elif not tem_texto(paginas):
                rel.sem_texto += 1  # PDF escaneado: precisaria de OCR
                indexado = False
            else:
                trechos = dividir_por_clausula(paginas)
                rel.trechos += indice.adicionar(
                    contrato, trechos, embedder.embed_documentos([t.texto for t in trechos])
                )
                rel.indexados += 1
                indexado = True

            if banco:
                banco.salvar_contrato(contrato, indexado)
                if indexado and gerador:
                    banco.salvar_clausulas(contrato.numero_controle, extrair_clausulas(paginas, gerador))
                    rel.clausulas_extraidas += 1
        except Exception as erro:  # um contrato com problema não derruba a ingestão inteira
            rel.erros.append(f"{contrato.numero_controle}: {erro}")
    return rel


def _data(texto: str) -> date:
    return date.fromisoformat(texto)


def main() -> None:
    parser = argparse.ArgumentParser(description="Indexa contratos do PNCP para o RAG.")
    parser.add_argument("--cnpj", default=config.PNCP_CNPJ_ORGAO, help="CNPJ do órgão, só números")
    parser.add_argument("--de", type=_data, required=True, help="data inicial de publicação (AAAA-MM-DD)")
    parser.add_argument("--ate", type=_data, required=True, help="data final de publicação (AAAA-MM-DD)")
    parser.add_argument("--limite", type=int, default=50, help="máximo de contratos nesta execução")
    parser.add_argument("--extrair", action="store_true", help="extrai cláusulas com o Gemini e grava no MySQL")
    parser.add_argument("--sem-mysql", action="store_true", help="só indexa no Chroma, sem gravar no MySQL")
    parser.add_argument("--reindexar", action="store_true", help="processa de novo contratos já indexados")
    args = parser.parse_args()

    if not args.cnpj:
        parser.error("informe --cnpj ou defina PNCP_CNPJ_ORGAO no .env")

    # Imports aqui para o --help funcionar sem chave e sem banco.
    from itertools import islice

    from rag.gemini import GeminiEmbedder, GeminiGerador
    from rag.indice import IndiceContratos

    cliente = ClientePNCP()
    banco = None
    if not args.sem_mysql:
        from rag.banco import BancoRAG

        banco = BancoRAG()

    try:
        relatorio = ingerir(
            contratos=islice(cliente.listar_contratos(args.cnpj, args.de, args.ate), args.limite),
            cliente=cliente,
            indice=IndiceContratos(config.CHROMA_PATH),
            embedder=GeminiEmbedder(),
            pasta_cache=Path(config.PDF_CACHE_PATH),
            banco=banco,
            gerador=GeminiGerador() if args.extrair and banco else None,
            reindexar=args.reindexar,
        )
    finally:
        if banco:
            banco.fechar()

    print(
        f"Contratos lidos: {relatorio.contratos} | indexados: {relatorio.indexados} "
        f"({relatorio.trechos} trechos) | já indexados: {relatorio.ja_indexados} | "
        f"sem documento: {relatorio.sem_documento} | PDF sem texto: {relatorio.sem_texto} | "
        f"cláusulas extraídas: {relatorio.clausulas_extraidas}"
    )
    for erro in relatorio.erros:
        print(f"  ❌ {erro}")


if __name__ == "__main__":
    main()
