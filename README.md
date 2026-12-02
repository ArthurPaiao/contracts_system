# Inteligência de Contratos Públicos

Coleta contratos do governo federal pela API do Portal da Transparência, guarda no MySQL e mostra um painel em Streamlit com indicadores, alerta de vencimento e um relatório escrito pelo Gemini.

![Dashboard](docs/img/dashboard-1.png)

## O que faz

- **Coleta** (`coleta_dados.py`): busca os contratos de um órgão (padrão: 26000, Ministério da Educação) num período, descarta registros sem informação útil e grava no MySQL. Rodar de novo atualiza o que já existe, sem duplicar.
- **Dashboard** (`dashboard.py`): total de contratos, modalidade e situação mais comuns, distribuição por situação e evolução mensal, filtrados por ano de assinatura.
- **Alerta de vencimento**: lista os contratos cuja vigência termina nos próximos 30 dias.
- **Relatório por IA** (`ia.py`): envia um resumo estatístico ao Gemini, que aponta tendências, riscos e sugestões.
- **Perguntas sobre os contratos (RAG)**: lê o texto completo dos contratos publicados no PNCP e responde perguntas como "quais contratos têm multa por rescisão acima de 10%?", citando contrato, cláusula e página.
- **Cláusulas extraídas**: o modelo preenche campos fixos de cada contrato (multa por rescisão, multa por atraso, índice de reajuste, garantia, prazo, prorrogação), que viram filtros numa tabela.

## Stack

Python, Streamlit, Plotly, pandas, MySQL, API do Portal da Transparência, API do PNCP, Gemini (SDK `google-genai`, geração e embeddings), Chroma, pypdf, Pydantic.

## Como o RAG funciona

```
PNCP (API pública)
  └─ lista os contratos do órgão no período
  └─ baixa os PDFs do termo de contrato (com cache em data/pdfs)
        └─ pypdf extrai o texto página a página
        └─ o texto é dividido por cláusula ("CLÁUSULA DÉCIMA - DAS SANÇÕES"),
           guardando as páginas de origem; cláusulas longas viram janelas com sobreposição
        └─ embeddings do Gemini (gemini-embedding-001, 768 dimensões, normalizados)
        └─ Chroma em disco, com metadados: contrato, fornecedor, cláusula, páginas, fim da vigência
Pergunta
  └─ embedding da pergunta → busca dos k trechos mais próximos (filtro opcional: só vigentes)
  └─ o Gemini responde usando só os trechos numerados e cita cada afirmação como [n]
  └─ a tela mostra a resposta e as fontes, marcando quais foram citadas
```

O Portal da Transparência traz só os dados cadastrais do contrato. O texto completo vem do PNCP, que publica os arquivos dos contratos feitos a partir da Lei 14.133/2021. PDFs escaneados (só imagem) são contados e ficam de fora nesta versão, porque precisariam de OCR.

### Avaliação

`rag/avaliacao.py` mede o RAG com perguntas de resposta conhecida (formato em `eval/perguntas.exemplo.jsonl`):

- **acerto@k**: o contrato certo aparece entre os trechos recuperados
- **MRR**: quão alto o contrato certo aparece na lista
- **resposta correta**: a resposta traz os valores esperados
- **citação correta**: a resposta cita um trecho do contrato certo

Os números ainda não estão aqui porque o conjunto de perguntas precisa ser montado a partir dos contratos indexados.

## Como rodar

1. Instale Python 3.11+ e um MySQL (o XAMPP serve).
2. Crie o banco:
   ```bash
   mysql -u root -p < schema.sql
   ```
3. Instale as dependências:
   ```bash
   python -m venv .venv
   source .venv/bin/activate   # no Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```
4. Copie `.env.example` para `.env` e preencha as chaves:
   - `PORTAL_API_KEY`: cadastro gratuito na [API de dados do Portal da Transparência](https://portaldatransparencia.gov.br/api-de-dados).
   - `GEMINI_API_KEY`: gerada no Google AI Studio.
5. Colete os dados e abra o painel:
   ```bash
   python coleta_dados.py
   streamlit run dashboard.py
   ```
6. Para o RAG, defina `PNCP_CNPJ_ORGAO` no `.env` (CNPJ do órgão, só números) e indexe um período:
   ```bash
   python -m rag.ingestao --de 2025-01-01 --ate 2025-03-31 --limite 50 --extrair
   ```
   Sem `--extrair`, só indexa para perguntas. Com `--sem-mysql`, não grava nada no banco.
7. Monte suas perguntas de avaliação e rode:
   ```bash
   python -m rag.avaliacao eval/perguntas.jsonl --k 8
   ```

As páginas **Perguntar aos contratos** e **Cláusulas extraídas** aparecem no menu lateral do Streamlit.

## Testes

```bash
pytest
```

Os testes cobrem a coleta, a regra de vencimento, o cliente do PNCP, a extração de PDF, a divisão por cláusula, o índice vetorial, a montagem da resposta com citação, a extração estruturada, a ingestão ponta a ponta e as métricas de avaliação. Eles usam um embedder e um modelo falsos, então rodam sem chave de API e sem rede.

## Estrutura

```
config.py          configuração lida do .env
coleta_dados.py    coleta no Portal da Transparência e grava no MySQL
dashboard.py       painel Streamlit
vencimentos.py     regras de vencimento (testáveis sem banco)
ia.py              relatório com Gemini
schema.sql         criação do banco e das tabelas
pages/             páginas do Streamlit: perguntas (RAG) e cláusulas extraídas
rag/pncp.py        cliente da API do PNCP
rag/pdf_texto.py   texto dos PDFs
rag/chunking.py    divisão por cláusula com páginas de origem
rag/gemini.py      embeddings, geração e saída estruturada
rag/indice.py      índice vetorial (Chroma)
rag/respostas.py   resposta com citação
rag/extracao.py    extração estruturada de cláusulas (Pydantic)
rag/banco.py       gravação das cláusulas no MySQL
rag/ingestao.py    pipeline de ingestão (CLI)
rag/avaliacao.py   métricas do RAG (CLI)
eval/              exemplo do conjunto de perguntas
tests/             testes com pytest
```

## Segurança

Nenhuma chave fica no código. Elas são lidas do arquivo `.env`, que está no `.gitignore`.
