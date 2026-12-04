"""
Testes do Marco 2: autenticação (401), autorização por objeto / BOLA (403 e 404),
CORS (preflight OPTIONS) e healthcheck público.

Execução:  pytest -v
"""

from app import config

BASE = "/api/v1"
CHAVES_ERRO = {"codigo_erro", "mensagem", "timestamp"}


def pedido(cliente_id="CLI-0042", produto="PROD-101", quantidade=1):
    return {
        "cliente_id": cliente_id,
        "itens": [{"produto_id": produto, "quantidade": quantidade}],
        "forma_pagamento": "PIX",
    }


def assert_erro(resp, status, codigo):
    assert resp.status_code == status, resp.text
    corpo = resp.json()
    assert set(corpo) == CHAVES_ERRO
    assert corpo["codigo_erro"] == codigo
    return corpo


# ---------------------------------------------------------------------------
# Rotas públicas
# ---------------------------------------------------------------------------

class TestRotasPublicas:
    def test_health_sem_chave(self, anonimo):
        resp = anonimo.get(f"{BASE}/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ONLINE", "servico": "MarketPulse API", "versao": "2.0.0"}

    def test_catalogo_e_publico(self, anonimo):
        assert anonimo.get(f"{BASE}/produtos").status_code == 200

    def test_swagger_e_publico(self, anonimo):
        assert anonimo.get("/docs").status_code == 200

    def test_swagger_documenta_a_chave(self, anonimo):
        esquema = anonimo.get("/openapi.json").json()
        assert "APIKeyHeader" in esquema["components"]["securitySchemes"]


# ---------------------------------------------------------------------------
# Requisito 1: autenticação (401)
# ---------------------------------------------------------------------------

class TestAutenticacao:
    def test_post_sem_chave_401(self, anonimo):
        resp = anonimo.post(f"{BASE}/pedidos", json=pedido())
        corpo = assert_erro(resp, 401, "NAO_AUTENTICADO")
        assert "X-API-Key" in corpo["mensagem"]
        assert resp.headers["www-authenticate"] == "ApiKey"

    def test_post_chave_errada_401(self, anonimo):
        resp = anonimo.post(f"{BASE}/pedidos", json=pedido(), headers={"X-API-Key": "chave-falsa"})
        assert_erro(resp, 401, "NAO_AUTENTICADO")

    def test_401_vem_antes_da_validacao_do_corpo(self, anonimo):
        # Corpo inválido + sem chave: bloqueia na autenticação, sem processar nada
        resp = anonimo.post(f"{BASE}/pedidos", json={"descricao": "Teste sem chave"})
        assert_erro(resp, 401, "NAO_AUTENTICADO")

    def test_401_nao_altera_estoque(self, anonimo, client):
        anonimo.post(f"{BASE}/pedidos", json=pedido(quantidade=5))
        mouse = next(p for p in client.get(f"{BASE}/produtos").json() if p["id_produto"] == "PROD-101")
        assert mouse["estoque_qtd"] == 15

    def test_patch_sem_chave_401(self, anonimo):
        resp = anonimo.patch(f"{BASE}/produtos/PROD-101/estoque", json={"quantidade_adicional": 5})
        assert_erro(resp, 401, "NAO_AUTENTICADO")

    def test_get_pedido_sem_chave_401(self, anonimo):
        assert_erro(anonimo.get(f"{BASE}/pedidos/PED-2026-001"), 401, "NAO_AUTENTICADO")

    def test_sem_chave_configurada_ninguem_entra(self, anonimo, monkeypatch):
        monkeypatch.delenv("API_KEY_SECRETA")
        monkeypatch.delenv("API_KEYS_CLIENTES")
        resp = anonimo.post(f"{BASE}/pedidos", json=pedido(), headers={"X-API-Key": ""})
        assert_erro(resp, 401, "NAO_AUTENTICADO")

    def test_lojista_cria_pedido_201(self, client):
        assert client.post(f"{BASE}/pedidos", json=pedido()).status_code == 201

    def test_cliente_cria_o_proprio_pedido_201(self, cliente_0042):
        resp = cliente_0042.post(f"{BASE}/pedidos", json=pedido("CLI-0042"))
        assert resp.status_code == 201
        assert resp.json()["cliente_id"] == "CLI-0042"


# ---------------------------------------------------------------------------
# Requisito 3: BOLA (OWASP API1)
# ---------------------------------------------------------------------------

class TestBola:
    def test_cliente_nao_cria_pedido_em_nome_de_outro_403(self, cliente_0042, client):
        resp = cliente_0042.post(f"{BASE}/pedidos", json=pedido("CLI-0099"))
        assert_erro(resp, 403, "ACESSO_NEGADO")
        mouse = next(p for p in client.get(f"{BASE}/produtos").json() if p["id_produto"] == "PROD-101")
        assert mouse["estoque_qtd"] == 15

    def test_cliente_ve_o_proprio_pedido(self, cliente_0042):
        id_pedido = cliente_0042.post(f"{BASE}/pedidos", json=pedido("CLI-0042")).json()["id_pedido"]
        assert cliente_0042.get(f"{BASE}/pedidos/{id_pedido}").status_code == 200

    def test_cliente_nao_ve_pedido_de_outro(self, cliente_0042, cliente_0099):
        id_pedido = cliente_0042.post(f"{BASE}/pedidos", json=pedido("CLI-0042")).json()["id_pedido"]
        resp = cliente_0099.get(f"{BASE}/pedidos/{id_pedido}")
        assert_erro(resp, 404, "PEDIDO_NAO_ENCONTRADO")

    def test_pedido_alheio_e_inexistente_respondem_igual(self, cliente_0042, cliente_0099):
        id_pedido = cliente_0042.post(f"{BASE}/pedidos", json=pedido("CLI-0042")).json()["id_pedido"]
        alheio = cliente_0099.get(f"{BASE}/pedidos/{id_pedido}").json()
        inexistente = cliente_0099.get(f"{BASE}/pedidos/PED-0000-999").json()
        assert alheio["codigo_erro"] == inexistente["codigo_erro"]
        assert alheio["mensagem"].replace(id_pedido, "X") == inexistente["mensagem"].replace("PED-0000-999", "X")

    def test_lojista_ve_pedido_de_qualquer_cliente(self, cliente_0042, client):
        id_pedido = cliente_0042.post(f"{BASE}/pedidos", json=pedido("CLI-0042")).json()["id_pedido"]
        assert client.get(f"{BASE}/pedidos/{id_pedido}").status_code == 200

    def test_cliente_nao_ajusta_estoque_403(self, cliente_0042):
        resp = cliente_0042.patch(f"{BASE}/produtos/PROD-101/estoque", json={"quantidade_adicional": 100})
        assert_erro(resp, 403, "ACESSO_NEGADO")


# ---------------------------------------------------------------------------
# Requisito 2: CORS
# ---------------------------------------------------------------------------

class TestCors:
    PREFLIGHT = {
        "Origin": "http://localhost:3000",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "Content-Type, X-API-Key",
    }

    def test_preflight_options_sem_chave(self, anonimo):
        resp = anonimo.options(f"{BASE}/pedidos", headers=self.PREFLIGHT)
        assert resp.status_code == 200
        assert resp.headers["access-control-allow-origin"] == "*"
        assert "POST" in resp.headers["access-control-allow-methods"]
        assert "x-api-key" in resp.headers["access-control-allow-headers"].lower()
        assert resp.headers["access-control-max-age"] == "3600"

    def test_preflight_do_patch(self, anonimo):
        headers = dict(self.PREFLIGHT, **{"Access-Control-Request-Method": "PATCH"})
        resp = anonimo.options(f"{BASE}/produtos/PROD-101/estoque", headers=headers)
        assert resp.status_code == 200
        assert "PATCH" in resp.headers["access-control-allow-methods"]

    def test_resposta_normal_tem_allow_origin(self, anonimo):
        resp = anonimo.get(f"{BASE}/produtos", headers={"Origin": "http://localhost:3000"})
        assert resp.headers["access-control-allow-origin"] == "*"

    def test_401_tambem_tem_allow_origin(self, anonimo):
        # Sem este cabeçalho, o navegador esconderia o JSON do 401 do front-end
        resp = anonimo.post(f"{BASE}/pedidos", json=pedido(), headers={"Origin": "http://localhost:3000"})
        assert resp.status_code == 401
        assert resp.headers["access-control-allow-origin"] == "*"


def test_origens_cors_configuraveis(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://loja.exemplo.com, http://localhost:3000")
    assert config.origens_cors() == ["https://loja.exemplo.com", "http://localhost:3000"]
