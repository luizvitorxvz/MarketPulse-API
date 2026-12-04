"""Fixtures compartilhadas pelos testes da MarketPulse API."""

import pytest
from fastapi.testclient import TestClient

from app import database
from app.main import app

# Chaves usadas SOMENTE nos testes (as reais ficam nas variáveis de ambiente do Render).
CHAVE_LOJISTA = "teste-lojista-123"
CHAVE_CLI_0042 = "teste-cliente-0042"
CHAVE_CLI_0099 = "teste-cliente-0099"


@pytest.fixture(autouse=True)
def ambiente(monkeypatch):
    """Cada teste começa com as chaves de teste, o catálogo inicial e sem pedidos."""
    monkeypatch.setenv("API_KEY_SECRETA", CHAVE_LOJISTA)
    monkeypatch.setenv(
        "API_KEYS_CLIENTES", f"CLI-0042:{CHAVE_CLI_0042},CLI-0099:{CHAVE_CLI_0099}"
    )
    database.inicializar_base()
    yield
    database.inicializar_base()


@pytest.fixture
def client():
    """Cliente HTTP autenticado como LOJISTA (acesso total)."""
    with TestClient(app, headers={"X-API-Key": CHAVE_LOJISTA}) as c:
        yield c


@pytest.fixture
def anonimo():
    """Cliente HTTP sem nenhuma chave."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def cliente_0042():
    with TestClient(app, headers={"X-API-Key": CHAVE_CLI_0042}) as c:
        yield c


@pytest.fixture
def cliente_0099():
    with TestClient(app, headers={"X-API-Key": CHAVE_CLI_0099}) as c:
        yield c
