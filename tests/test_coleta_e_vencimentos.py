from datetime import datetime

import pandas as pd

from coleta_dados import formata_data_para_sql, monta_registro
from vencimentos import contratos_vencendo, contratos_vencidos


def test_formata_data_aceita_formato_brasileiro_e_iso():
    # Arrange / Act / Assert
    assert formata_data_para_sql("29/01/2024") == "2024-01-29"
    assert formata_data_para_sql("2024-01-29") == "2024-01-29"
    assert formata_data_para_sql("2024-01-29T10:30:00") == "2024-01-29"


def test_formata_data_invalida_ou_vazia_vira_none():
    assert formata_data_para_sql("") is None
    assert formata_data_para_sql(None) is None
    assert formata_data_para_sql("29-01-2024") is None


def test_monta_registro_ignora_situacao_nao_se_aplica():
    contrato = {"id": 1, "situacaoContrato": {"descricao": "NÃO SE APLICA"}}
    assert monta_registro(contrato) is None


def test_monta_registro_ignora_modalidade_sem_informacao():
    contrato = {"id": 1, "modalidadeCompra": "Sem informação"}
    assert monta_registro(contrato) is None


def test_monta_registro_extrai_descricao_e_datas():
    contrato = {
        "id": 42,
        "numero": "12/2023",
        "objeto": "Limpeza predial",
        "situacaoContrato": {"descricao": "Publicado"},
        "modalidadeCompra": {"descricao": "Pregão"},
        "dataFimVigencia": "31/12/2024",
    }

    registro = monta_registro(contrato)

    assert registro[0] == 42
    assert registro[5] == "Publicado"
    assert registro[6] == "Pregão"
    assert registro[9] == "2024-12-31"


def _df(datas_fim):
    return pd.DataFrame({"numero": [str(i) for i in range(len(datas_fim))],
                         "dataFimVigencia": pd.to_datetime(datas_fim)})


def test_vencendo_pega_so_os_proximos_30_dias():
    # Arrange
    hoje = datetime(2026, 12, 2)
    df = _df(["2026-11-30", "2026-12-02", "2026-12-20", "2027-01-01", "2027-02-01"])

    # Act
    resultado = contratos_vencendo(df, dias=30, hoje=hoje)

    # Assert: já vencido e depois de 30 dias ficam de fora
    assert list(resultado["dataFimVigencia"].dt.strftime("%Y-%m-%d")) == [
        "2026-12-02", "2026-12-20", "2027-01-01"
    ]


def test_vencidos_pega_so_datas_passadas():
    hoje = datetime(2026, 12, 2)
    df = _df(["2026-11-30", "2026-12-02", None])

    resultado = contratos_vencidos(df, hoje=hoje)

    assert len(resultado) == 1


def test_vencendo_com_df_vazio_nao_quebra():
    assert contratos_vencendo(pd.DataFrame()).empty
