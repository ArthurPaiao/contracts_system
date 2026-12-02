"""Índice vetorial dos trechos de contrato, guardado em disco com Chroma."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import chromadb

from rag.chunking import Trecho
from rag.pncp import ContratoPNCP

COLECAO = "trechos_contratos"


@dataclass(frozen=True)
class Resultado:
    id: str
    texto: str
    metadados: dict
    distancia: float

    @property
    def numero_controle(self) -> str:
        return self.metadados["numero_controle"]


def _data_int(valor: str | None) -> int:
    """'2025-03-31' -> 20250331. Datas ausentes viram 0, para o filtro numérico funcionar."""
    return int(valor.replace("-", "")) if valor else 0


class IndiceContratos:
    def __init__(self, caminho: str | None = None, cliente=None):
        self.cliente = cliente or chromadb.PersistentClient(path=caminho or "data/chroma")
        self.colecao = self.cliente.get_or_create_collection(COLECAO, metadata={"hnsw:space": "cosine"})

    def adicionar(self, contrato: ContratoPNCP, trechos: list[Trecho], embeddings: list[list[float]]) -> int:
        if len(trechos) != len(embeddings):
            raise ValueError("cada trecho precisa de um embedding")
        if not trechos:
            return 0
        self.remover_contrato(contrato.numero_controle)  # reindexar sem deixar trecho velho
        self.colecao.add(
            ids=[f"{contrato.numero_controle}#{t.ordem}" for t in trechos],
            documents=[t.texto for t in trechos],
            embeddings=embeddings,
            metadatas=[
                {
                    "numero_controle": contrato.numero_controle,
                    "cnpj": contrato.cnpj,
                    "numero": contrato.numero or "",
                    "fornecedor": contrato.fornecedor or "",
                    "objeto": (contrato.objeto or "")[:500],
                    "vigencia_fim": _data_int(contrato.vigencia_fim),
                    "clausula": t.clausula,
                    "pagina_inicial": t.pagina_inicial,
                    "pagina_final": t.pagina_final,
                }
                for t in trechos
            ],
        )
        return len(trechos)

    def remover_contrato(self, numero_controle: str) -> None:
        self.colecao.delete(where={"numero_controle": numero_controle})

    def contem(self, numero_controle: str) -> bool:
        return bool(self.colecao.get(where={"numero_controle": numero_controle}, limit=1)["ids"])

    def total(self) -> int:
        return self.colecao.count()

    def buscar(
        self,
        embedding: list[float],
        k: int = 8,
        cnpj: str | None = None,
        vigente_em: date | None = None,
    ) -> list[Resultado]:
        filtros = []
        if cnpj:
            filtros.append({"cnpj": cnpj})
        if vigente_em:
            filtros.append({"vigencia_fim": {"$gte": int(vigente_em.strftime("%Y%m%d"))}})
        where = filtros[0] if len(filtros) == 1 else ({"$and": filtros} if filtros else None)

        r = self.colecao.query(query_embeddings=[embedding], n_results=k, where=where)
        return [
            Resultado(id=i, texto=doc, metadados=meta, distancia=dist)
            for i, doc, meta, dist in zip(r["ids"][0], r["documents"][0], r["metadatas"][0], r["distances"][0])
        ]
