"""Configuração lida do ambiente (.env). Nenhum segredo fica no código."""
import os

from dotenv import load_dotenv

load_dotenv()


def _env(nome: str, padrao: str = "") -> str:
    return os.getenv(nome, padrao).strip()


PORTAL_API_KEY = _env("PORTAL_API_KEY")
PORTAL_URL = "https://api.portaldatransparencia.gov.br/api-de-dados/contratos"
PORTAL_CODIGO_ORGAO = _env("PORTAL_CODIGO_ORGAO", "26000")
PORTAL_DATA_INICIAL = _env("PORTAL_DATA_INICIAL", "01/01/2014")
PORTAL_DATA_FINAL = _env("PORTAL_DATA_FINAL", "31/01/2024")

GEMINI_API_KEY = _env("GEMINI_API_KEY")
GEMINI_MODEL = _env("GEMINI_MODEL", "gemini-3.8-flash")

DB_CONFIG = {
    "host": _env("MYSQL_HOST", "127.0.0.1"),
    "port": int(_env("MYSQL_PORT", "3306")),
    "user": _env("MYSQL_USER", "root"),
    "password": _env("MYSQL_PASSWORD"),
    "database": _env("MYSQL_DATABASE", "db_contratos"),
}
