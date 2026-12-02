"""Página de cláusulas: campos extraídos pelo modelo, filtráveis como tabela."""
import mysql.connector
import pandas as pd
import streamlit as st

import config

st.set_page_config(page_title="Cláusulas extraídas", layout="wide")
st.title("📑 Cláusulas extraídas dos contratos")

CONSULTA = """
SELECT c.numero, c.fornecedor, c.objeto, c.dataVigenciaFim, c.valorGlobal,
       k.multa_rescisao_percentual, k.multa_atraso_percentual_dia, k.indice_reajuste,
       k.garantia_percentual, k.prazo_vigencia_meses, k.permite_prorrogacao,
       k.multa_rescisao_trecho, c.numeroControlePNCP
FROM tb_clausulas k
JOIN tb_contratos_pncp c ON c.numeroControlePNCP = k.numeroControlePNCP
"""


@st.cache_data(ttl=600)
def carregar() -> pd.DataFrame:
    try:
        conn = mysql.connector.connect(**config.DB_CONFIG)
        try:
            return pd.read_sql(CONSULTA, conn)
        finally:
            conn.close()
    except mysql.connector.Error as err:
        st.error(f"Erro de conexão com o MySQL: {err}")
        return pd.DataFrame()


df = carregar()
if df.empty:
    st.warning("Nenhuma cláusula extraída ainda. Rode a ingestão com `--extrair`.")
    st.stop()

multa_min = st.slider("Multa por rescisão mínima (%)", 0.0, 100.0, 0.0, step=0.5)
indices = sorted(df["indice_reajuste"].dropna().unique())
escolhidos = st.multiselect("Índice de reajuste", indices)

filtro = df["multa_rescisao_percentual"].fillna(-1) >= multa_min if multa_min > 0 else pd.Series(True, index=df.index)
if escolhidos:
    filtro &= df["indice_reajuste"].isin(escolhidos)

st.metric("Contratos", int(filtro.sum()))
st.dataframe(df[filtro], width="stretch", hide_index=True)
