"""Cliente da API pública do PNCP (Portal Nacional de Contratações Públicas).

Endpoints usados (manuais oficiais do PNCP):
- Consulta de contratos por data de publicação: GET {CONSULTA}/v1/contratos
- Documentos de um contrato: GET {PNCP}/v1/orgaos/{cnpj}/contratos/{ano}/{sequencial}/arquivos
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterator

import requests

BASE_CONSULTA = "https://pncp.gov.br/api/consulta"
BASE_PNCP = "https://pncp.gov.br/api/pncp"
TIMEOUT_SEGUNDOS = 60
TAMANHO_PAGINA_MAX = 500


@dataclass(frozen=True)
class ContratoPNCP:
    numero_controle: str
    cnpj: str
    ano: int
    sequencial: int
    numero: str | None
    objeto: str | None
    fornecedor: str | None
    valor_global: float | None
    data_assinatura: str | None
    vigencia_inicio: str | None
    vigencia_fim: str | None


def _data_iso(valor) -> str | None:
    if not valor:
        return None
    return str(valor)[:10]


def parse_contrato(item: dict) -> ContratoPNCP:
    """Converte um item da API de consulta para ContratoPNCP."""
    orgao = item.get("orgaoEntidade") or {}
    return ContratoPNCP(
        numero_controle=item["numeroControlePNCP"],
        cnpj=orgao.get("cnpj", ""),
        ano=int(item["anoContrato"]),
        sequencial=int(item["sequencialContrato"]),
        numero=item.get("numeroContratoEmpenho"),
        objeto=item.get("objetoContrato"),
        fornecedor=item.get("nomeRazaoSocialFornecedor"),
        valor_global=item.get("valorGlobal"),
        data_assinatura=_data_iso(item.get("dataAssinatura")),
        vigencia_inicio=_data_iso(item.get("dataVigenciaInicio")),
        vigencia_fim=_data_iso(item.get("dataVigenciaFim")),
    )


def janelas_mensais(inicio: date, fim: date) -> Iterator[tuple[date, date]]:
    """Divide o período em janelas de até um mês, para não estourar limites da API."""
    atual = inicio
    while atual <= fim:
        proximo_mes = (atual.replace(day=1) + timedelta(days=32)).replace(day=1)
        yield atual, min(proximo_mes - timedelta(days=1), fim)
        atual = proximo_mes


class ClientePNCP:
    def __init__(self, sessao: requests.Session | None = None):
        self.sessao = sessao or requests.Session()
        self.sessao.headers.setdefault("Accept", "application/json")

    def _get(self, url: str, **params):
        resposta = self.sessao.get(url, params=params or None, timeout=TIMEOUT_SEGUNDOS)
        if resposta.status_code == 204:
            return None
        resposta.raise_for_status()
        return resposta.json()

    def listar_contratos(self, cnpj: str, inicio: date, fim: date) -> Iterator[ContratoPNCP]:
        """Todos os contratos do órgão publicados no período, página a página."""
        for janela_inicio, janela_fim in janelas_mensais(inicio, fim):
            pagina = 1
            while True:
                corpo = self._get(
                    f"{BASE_CONSULTA}/v1/contratos",
                    dataInicial=janela_inicio.strftime("%Y%m%d"),
                    dataFinal=janela_fim.strftime("%Y%m%d"),
                    cnpjOrgao=cnpj,
                    pagina=pagina,
                    tamanhoPagina=TAMANHO_PAGINA_MAX,
                )
                if not corpo or not corpo.get("data"):
                    break
                for item in corpo["data"]:
                    yield parse_contrato(item)
                if not corpo.get("paginasRestantes"):
                    break
                pagina += 1

    def listar_documentos(self, contrato: ContratoPNCP) -> list[dict]:
        corpo = self._get(
            f"{BASE_PNCP}/v1/orgaos/{contrato.cnpj}/contratos/{contrato.ano}/{contrato.sequencial}/arquivos"
        )
        if not corpo:
            return []
        if isinstance(corpo, dict):  # o manual descreve a lista dentro de "documentos"
            return corpo.get("documentos", [])
        return corpo

    def baixar_documento(self, documento: dict) -> bytes:
        url = documento.get("url") or f"{BASE_PNCP}{documento['uri']}"
        resposta = self.sessao.get(url, timeout=TIMEOUT_SEGUNDOS)
        resposta.raise_for_status()
        return resposta.content


def documentos_do_termo(documentos: list[dict]) -> list[dict]:
    """Prefere os arquivos do tipo contrato; se nenhum tiver esse tipo, usa todos."""
    termos = [d for d in documentos if "contrato" in str(d.get("tipoDocumentoNome", "")).lower()]
    return termos or documentos
