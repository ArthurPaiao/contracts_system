"""Dashboard Streamlit: indicadores, vencimentos e relatório por IA."""
import mysql.connector
import pandas as pd
import plotly.express as px
import streamlit as st

import config
from ia import analisar_com_ia
from vencimentos import contratos_vencendo

DIAS_ALERTA = 30
COLUNAS_DATA = ["dataAssinatura", "dataInicioVigencia", "dataFimVigencia"]

st.set_page_config(page_title="Inteligência de Contratos", layout="wide")


@st.cache_data(ttl=600)
def carregar_dados_do_banco() -> pd.DataFrame:
    """Lê a tabela de contratos do MySQL para um DataFrame."""
    try:
        conn = mysql.connector.connect(**config.DB_CONFIG)
        try:
            df = pd.read_sql("SELECT * FROM tb_contratos", conn)
        finally:
            conn.close()
    except mysql.connector.Error as err:
        st.error(f"Erro de conexão com o MySQL: {err}")
        return pd.DataFrame()

    for coluna in COLUNAS_DATA:
        if coluna in df.columns:
            df[coluna] = pd.to_datetime(df[coluna], errors="coerce")
    return df


st.title("🏛️ Monitoramento de Contratos Públicos com IA")

df = carregar_dados_do_banco()
if df.empty:
    st.warning("⚠️ O banco está vazio ou não foi possível conectar. Rode `python coleta_dados.py` primeiro.")
    st.stop()

# --- Alerta de vencimento ---
vencendo = contratos_vencendo(df, dias=DIAS_ALERTA)
if not vencendo.empty:
    qtd = len(vencendo)
    st.toast(f"⚠️ {qtd} contratos vencem nos próximos {DIAS_ALERTA} dias!", icon="🔥")
    with st.expander(f"🔥 {qtd} contratos vencem nos próximos {DIAS_ALERTA} dias", expanded=True):
        colunas = [c for c in ["numero", "objeto", "dataFimVigencia", "situacaoContrato"] if c in vencendo.columns]
        st.dataframe(
            vencendo[colunas].sort_values(by="dataFimVigencia"),
            width="stretch",
            hide_index=True,
        )
else:
    st.info(f"Nenhum contrato vence nos próximos {DIAS_ALERTA} dias.")

# --- Filtro por ano ---
anos = sorted(df["dataAssinatura"].dt.year.dropna().astype(int).unique(), reverse=True)
if anos:
    ano = st.selectbox("Filtrar por ano de assinatura", anos)
    df_view = df[df["dataAssinatura"].dt.year == ano].copy()
else:
    st.warning("Não há datas de assinatura válidas nos dados.")
    ano = "todos"
    df_view = df.copy()

# --- KPIs ---
st.divider()
kpi1, kpi2, kpi3 = st.columns(3)
total = len(df_view)
modalidade_principal = df_view["modalidadeCompra"].mode()[0] if total else "N/A"
situacao_principal = df_view["situacaoContrato"].mode()[0] if total else "N/A"
kpi1.metric("Total de contratos", total)
kpi2.metric("Modalidade mais comum", str(modalidade_principal))
kpi3.metric("Situação mais comum", str(situacao_principal))

# --- Gráficos ---
st.divider()
col1, col2 = st.columns(2)
with col1:
    st.subheader("Distribuição por situação")
    if total:
        st.plotly_chart(px.pie(df_view, names="situacaoContrato", hole=0.4), width="stretch")
with col2:
    st.subheader("Evolução mensal")
    if total:
        df_view["mes"] = df_view["dataAssinatura"].dt.strftime("%Y-%m")
        por_mes = df_view.groupby("mes").size().reset_index(name="Quantidade")
        st.plotly_chart(px.bar(por_mes, x="mes", y="Quantidade"), width="stretch")

# --- IA ---
st.divider()
st.header("🤖 Análise estratégica (IA)")
if st.button("Gerar relatório de inteligência"):
    if df_view.empty:
        st.error("Não há dados filtrados para analisar.")
    else:
        with st.spinner("A IA está analisando os padrões..."):
            resumo = f"""
            Ano de assinatura: {ano}
            Total de contratos: {total}
            Principais modalidades de compra: {df_view['modalidadeCompra'].value_counts().head(3).to_dict()}
            Principais situações: {df_view['situacaoContrato'].value_counts().head(3).to_dict()}
            Contratos (de todos os anos) que vencem nos próximos {DIAS_ALERTA} dias: {len(vencendo)}
            """
            st.markdown("### 📝 Relatório gerado")
            st.markdown(analisar_com_ia(resumo))
