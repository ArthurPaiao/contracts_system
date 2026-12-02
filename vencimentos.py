"""Regras de vencimento de contratos, separadas do dashboard para poder testar."""
from datetime import datetime, timedelta

import pandas as pd


def contratos_vencendo(df: pd.DataFrame, dias: int = 30, hoje: datetime | None = None) -> pd.DataFrame:
    """Contratos cuja vigência termina entre hoje e hoje + `dias` (inclusive)."""
    if df.empty or "dataFimVigencia" not in df.columns:
        return df.iloc[0:0]

    hoje = pd.Timestamp(hoje or datetime.now()).normalize()
    limite = hoje + timedelta(days=dias)
    fim = pd.to_datetime(df["dataFimVigencia"], errors="coerce")
    return df[(fim >= hoje) & (fim <= limite)]


def contratos_vencidos(df: pd.DataFrame, hoje: datetime | None = None) -> pd.DataFrame:
    """Contratos cuja vigência já terminou."""
    if df.empty or "dataFimVigencia" not in df.columns:
        return df.iloc[0:0]

    hoje = pd.Timestamp(hoje or datetime.now()).normalize()
    fim = pd.to_datetime(df["dataFimVigencia"], errors="coerce")
    return df[fim < hoje]
