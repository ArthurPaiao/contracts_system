# Inteligência de Contratos Públicos

Coleta contratos do governo federal pela API do Portal da Transparência, guarda no MySQL e mostra um painel em Streamlit com indicadores, alerta de vencimento e um relatório escrito pelo Gemini.

![Dashboard](docs/img/dashboard-1.png)

## O que faz

- **Coleta** (`coleta_dados.py`): busca os contratos de um órgão (padrão: 26000, Ministério da Educação) num período, descarta registros sem informação útil e grava no MySQL. Rodar de novo atualiza o que já existe, sem duplicar.
- **Dashboard** (`dashboard.py`): total de contratos, modalidade e situação mais comuns, distribuição por situação e evolução mensal, filtrados por ano de assinatura.
- **Alerta de vencimento**: lista os contratos cuja vigência termina nos próximos 30 dias.
- **Relatório por IA** (`ia.py`): envia um resumo estatístico ao Gemini, que aponta tendências, riscos e sugestões.

## Stack

Python, Streamlit, Plotly, pandas, MySQL, API do Portal da Transparência, Gemini (SDK `google-genai`).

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

## Testes

```bash
pytest
```

Os testes cobrem a conversão de datas, o filtro de registros e a regra de vencimento.

## Estrutura

```
config.py          configuração lida do .env
coleta_dados.py    coleta no Portal da Transparência e grava no MySQL
dashboard.py       painel Streamlit
vencimentos.py     regras de vencimento (testáveis sem banco)
ia.py              relatório com Gemini
schema.sql         criação do banco e da tabela
tests/             testes com pytest
```

## Segurança

Nenhuma chave fica no código. Elas são lidas do arquivo `.env`, que está no `.gitignore`.
