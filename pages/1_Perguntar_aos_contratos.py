"""Página de perguntas: RAG sobre o texto completo dos contratos, com citação."""
from datetime import date

import streamlit as st

import config
from rag.indice import IndiceContratos
from rag.respostas import descrever_fonte, responder

st.set_page_config(page_title="Perguntar aos contratos", layout="wide")
st.title("💬 Perguntar aos contratos")
st.caption("As respostas usam só o texto dos contratos indexados e citam a cláusula e a página de origem.")


@st.cache_resource
def recursos():
    from rag.gemini import GeminiEmbedder, GeminiGerador

    return IndiceContratos(config.CHROMA_PATH), GeminiEmbedder(), GeminiGerador()


try:
    indice, embedder, gerador = recursos()
except RuntimeError as erro:  # sem chave do Gemini
    st.error(str(erro))
    st.stop()

if indice.total() == 0:
    st.warning("Nenhum contrato indexado ainda. Rode `python -m rag.ingestao --de AAAA-MM-DD --ate AAAA-MM-DD`.")
    st.stop()

col1, col2 = st.columns([3, 1])
so_vigentes = col2.toggle("Só contratos vigentes", value=False)
k = col2.slider("Trechos consultados", 3, 15, 8)
pergunta = col1.text_input("Pergunta", placeholder="Quais contratos têm multa por rescisão acima de 10%?")

if pergunta:
    with st.spinner("Buscando nos contratos..."):
        resposta = responder(
            pergunta, indice, embedder, gerador, k=k, vigente_em=date.today() if so_vigentes else None
        )
    st.markdown(resposta.texto)

    if resposta.fontes:
        st.subheader("Fontes")
        citadas = {r.id for r in resposta.fontes_citadas}
        for i, r in enumerate(resposta.fontes, start=1):
            marca = "✅" if r.id in citadas else "▫️"
            with st.expander(f"{marca} [{i}] {descrever_fonte(r)}"):
                st.text(r.texto)
