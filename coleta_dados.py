"""Coleta contratos na API do Portal da Transparência e grava no MySQL.

Rodar de novo é seguro: contratos já gravados são atualizados (upsert),
em vez de quebrar por id duplicado.
"""
from datetime import datetime

import mysql.connector
import requests

import config

TIMEOUT_SEGUNDOS = 60

# Situações e modalidades que não trazem informação útil para a análise.
SITUACOES_IGNORADAS = {"não se aplica"}
MODALIDADES_IGNORADAS = {"sem informação"}

UPSERT_SQL = """
INSERT INTO tb_contratos (
    id, numero, objeto, numeroProcesso, fundamentoLegal, situacaoContrato,
    modalidadeCompra, dataAssinatura, dataInicioVigencia, dataFimVigencia
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
    numero = VALUES(numero),
    objeto = VALUES(objeto),
    numeroProcesso = VALUES(numeroProcesso),
    fundamentoLegal = VALUES(fundamentoLegal),
    situacaoContrato = VALUES(situacaoContrato),
    modalidadeCompra = VALUES(modalidadeCompra),
    dataAssinatura = VALUES(dataAssinatura),
    dataInicioVigencia = VALUES(dataInicioVigencia),
    dataFimVigencia = VALUES(dataFimVigencia)
"""


def formata_data_para_sql(data_string, contrato_id=None):
    """Converte a data da API (DD/MM/AAAA ou ISO, com ou sem hora) para AAAA-MM-DD."""
    if not data_string:
        return None

    texto = str(data_string).strip().split("T")[0]
    for formato in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, formato).strftime("%Y-%m-%d")
        except ValueError:
            continue

    print(f"⚠️ Contrato {contrato_id}: data '{data_string}' não reconhecida, gravando NULL.")
    return None


def extrai_valor_seguro(contrato, chave):
    """Retorna a 'descricao' quando o campo vem como objeto, ou o próprio valor."""
    valor = contrato.get(chave)
    if isinstance(valor, dict):
        return valor.get("descricao")
    return valor


def monta_registro(contrato):
    """Transforma um contrato da API na tupla do INSERT, ou None se deve ser ignorado."""
    contrato_id = contrato.get("id")
    situacao = extrai_valor_seguro(contrato, "situacaoContrato")
    modalidade = extrai_valor_seguro(contrato, "modalidadeCompra")

    if str(situacao).strip().lower() in SITUACOES_IGNORADAS:
        return None
    if str(modalidade).strip().lower() in MODALIDADES_IGNORADAS:
        return None

    return (
        contrato_id,
        contrato.get("numero"),
        contrato.get("objeto"),
        contrato.get("numeroProcesso"),
        contrato.get("fundamentoLegal"),
        situacao,
        modalidade,
        formata_data_para_sql(contrato.get("dataAssinatura"), contrato_id),
        formata_data_para_sql(contrato.get("dataInicioVigencia"), contrato_id),
        formata_data_para_sql(contrato.get("dataFimVigencia"), contrato_id),
    )


def insere_dados_sql(dados):
    """Grava (ou atualiza) uma página de contratos. Retorna quantos foram gravados."""
    registros = [r for r in (monta_registro(c) for c in dados) if r is not None]
    ignorados = len(dados) - len(registros)

    if not registros:
        print("   ⚠️ Todos os contratos desta página foram filtrados.")
        return 0

    cnx = None
    try:
        cnx = mysql.connector.connect(**config.DB_CONFIG)
        with cnx.cursor() as cursor:
            cursor.executemany(UPSERT_SQL, registros)
        cnx.commit()
        print(f"   ✅ {len(registros)} gravados. (🚫 {ignorados} filtrados)")
        return len(registros)
    except mysql.connector.Error as err:
        print(f"   ❌ Erro no MySQL: {err}")
        return 0
    finally:
        if cnx and cnx.is_connected():
            cnx.close()


def consulta_dados_e_salva_todas_paginas():
    if not config.PORTAL_API_KEY:
        raise SystemExit("Defina PORTAL_API_KEY no arquivo .env (veja .env.example).")

    headers = {"chave-api-dados": config.PORTAL_API_KEY, "Accept": "application/json"}
    params = {
        "dataInicial": config.PORTAL_DATA_INICIAL,
        "dataFinal": config.PORTAL_DATA_FINAL,
        "codigoOrgao": config.PORTAL_CODIGO_ORGAO,
        "pagina": 1,
    }
    total = 0

    print(f"--- Coletando contratos do órgão {params['codigoOrgao']} ---")
    while True:
        print(f"\nBuscando página {params['pagina']}...")
        try:
            resposta = requests.get(
                config.PORTAL_URL, headers=headers, params=params, timeout=TIMEOUT_SEGUNDOS
            )
        except requests.exceptions.RequestException as erro:
            print(f"❌ Erro de conexão: {erro}")
            break

        if resposta.status_code in (401, 403):
            print("❌ Chave da API recusada. Confira PORTAL_API_KEY no .env.")
            break
        if resposta.status_code != 200:
            print(f"❌ Erro na API {resposta.status_code}: {resposta.text[:300]}")
            break

        dados = resposta.json()
        if not dados:
            print("✅ Fim da coleta.")
            break

        print(f"   Página {params['pagina']}: {len(dados)} contratos.")
        total += insere_dados_sql(dados)
        params["pagina"] += 1

    print(f"\n--- Concluído. Total gravado: {total} ---")


if __name__ == "__main__":
    consulta_dados_e_salva_todas_paginas()
