# MarketPulse API — Varejo & E-commerce

API RESTful da rede **MarketPulse Varejo** para consulta de catálogo, fechamento de pedidos de compra e ajuste de estoque.

Projeto Extraclasse — **Prática 3 (Marco 1)** e **Prática 4 (Marco 2)** da disciplina *Computação em Nuvem e Arquitetura Orientada a Serviços (SOA)*, Bacharelado em Ciência da Computação (7º Período), IFPA Campus Ananindeua. Prof. M.Sc. Fábio Ferreira.

**Domínio 3 — Varejo & E-commerce**

**URL pública (Render, HTTPS):** `https://SEU-SERVICO.onrender.com` · Swagger em `/docs` · healthcheck em `/api/v1/health`

## Equipe

| Integrante | Responsabilidade |
|---|---|
| Luiz Vitor | Camada de persistência (`app/database.py`), estrutura do projeto e README |
| Mateus Souza | Contrato do serviço / DTOs (`app/schemas.py`) |
| Ricardo Silva | Regras de negócio (`app/services.py`) e testes automatizados (`tests/`) |
| Samuel Amoras | Endpoints e tratamento de erros (`app/main.py`) e coleção do Postman |

## Tecnologias

- Python 3.10+
- FastAPI (Swagger UI / OpenAPI automático)
- Pydantic v2 (DTOs)
- Uvicorn (servidor ASGI)
- Persistência em memória

## Arquitetura em camadas

```
MarketPulse-API/
├── app/
│   ├── __init__.py
│   ├── main.py        # Camada web: rotas, status codes e tratamento de exceções
│   ├── schemas.py     # DTOs de entrada, saída e erro (contrato do serviço)
│   ├── services.py    # Regras de negócio, validações e autorização por objeto (BOLA)
│   ├── database.py    # Persistência em memória (repositório)
│   ├── seguranca.py   # Identifica quem chama a API a partir da X-API-Key (Marco 2)
│   └── config.py      # Lê segredos e CORS das variáveis de ambiente (Marco 2)
├── tests/
│   ├── conftest.py        # Fixtures (chaves de teste, base reiniciada a cada teste)
│   ├── test_api.py        # Testes de ponta a ponta dos 4 endpoints (HTTP)
│   ├── test_services.py   # Testes unitários das regras de negócio (sem HTTP)
│   └── test_seguranca.py  # Autenticação 401, BOLA 403/404, CORS e healthcheck
├── Dockerfile             # Imagem multi-stage python:3.11-alpine + Uvicorn
├── .dockerignore
├── .env.example           # Modelo das variáveis de ambiente (sem segredos reais)
├── MarketPulse-API-Collection.postman_collection.json
├── requirements.txt
└── README.md
```

Fluxo de uma requisição: `main.py` → `services.py` → `database.py`. As rotas só recebem e devolvem DTOs de `schemas.py`. A camada de serviços não conhece HTTP: ela lança exceções de domínio, que `main.py` traduz para status codes.

## Princípios SOA aplicados (Thomas Erl)

| Princípio | Como foi aplicado |
|---|---|
| **Contrato Padronizado** | Todo payload passa por DTOs Pydantic. Campos extras são recusados (`extra="forbid"`). Todos os erros seguem o formato único `{codigo_erro, mensagem, timestamp}`. |
| **Baixo Acoplamento** | Camadas separadas. A regra de negócio lança exceções de domínio e não depende do FastAPI. A persistência é acessada só por funções de repositório. |
| **Abstração de Serviço** | Os modelos internos de persistência (dataclasses em `database.py`) são diferentes dos DTOs e nunca são expostos. Não há *Abstraction Leakage*. |
| **Statelessness** | Não há sessão de usuário. Cada requisição traz no payload e nos parâmetros tudo o que precisa para ser processada. |

## Como executar localmente

```bash
# 1. Clonar o repositório
git clone https://github.com/luizvitorxvz/MarketPulse-API.git
cd MarketPulse-API

# 2. Criar e ativar o ambiente virtual
python -m venv venv
# Linux/macOS:
source venv/bin/activate
# Windows:
venv\Scripts\activate

# 3. Instalar dependências
pip install -r requirements.txt

# 4. Definir as chaves (só para testar localmente; use valores seus)
# Windows (PowerShell):
$env:API_KEY_SECRETA="chave-lojista-local"
$env:API_KEYS_CLIENTES="CLI-0042:chave-cliente-42,CLI-0099:chave-cliente-99"
# Linux/macOS:
export API_KEY_SECRETA="chave-lojista-local"
export API_KEYS_CLIENTES="CLI-0042:chave-cliente-42,CLI-0099:chave-cliente-99"

# 5. Subir a API
uvicorn app.main:app --reload
```

- API: http://localhost:8000
- **Swagger UI:** http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

> Os dados ficam em memória: a cada reinício da API o catálogo volta ao estado inicial e os pedidos são apagados.

## Endpoints

| # | Verbo | Rota | Sucesso | Erros |
|---|---|---|---|---|
| 1 | GET | `/api/v1/produtos?categoria=` | 200: lista de produtos | — |
| 2 | POST | `/api/v1/pedidos` | 201: `PedidoDTO` | 404 produto inexistente · 400 estoque insuficiente ou payload inválido |
| 3 | GET | `/api/v1/pedidos/{id_pedido}` | 200: `PedidoDTO` | 404 pedido inexistente |
| 4 | PATCH | `/api/v1/produtos/{id_produto}/estoque` | 200: estoque anterior e atualizado | 404 produto inexistente · 400 estoque negativo |

### Exemplo: fechar pedido

```http
POST /api/v1/pedidos
Content-Type: application/json

{
  "cliente_id": "CLI-0042",
  "itens": [
    {"produto_id": "PROD-101", "quantidade": 2},
    {"produto_id": "PROD-202", "quantidade": 1}
  ],
  "forma_pagamento": "PIX"
}
```

Resposta `201 Created`:

```json
{
  "id_pedido": "PED-2026-001",
  "cliente_id": "CLI-0042",
  "itens_detalhados": [
    {"produto_id": "PROD-101", "nome_produto": "Mouse Sem Fio", "quantidade": 2, "preco_unitario": 89.9, "subtotal": 179.8},
    {"produto_id": "PROD-202", "nome_produto": "Fone Bluetooth TWS", "quantidade": 1, "preco_unitario": 159.9, "subtotal": 159.9}
  ],
  "valor_total": 339.7,
  "status": "PENDENTE_PAGAMENTO",
  "data_pedido": "2026-11-10T14:30:00Z"
}
```

### Formato padronizado de erro

```json
{
  "codigo_erro": "ESTOQUE_INSUFICIENTE",
  "mensagem": "Estoque insuficiente para 'Headset Gamer USB' (PROD-103): solicitado 999, disponível 5.",
  "timestamp": "2026-11-05T14:30:00Z"
}
```

| `codigo_erro` | Status | Quando ocorre |
|---|---|---|
| `PRODUTO_NAO_ENCONTRADO` | 404 | `produto_id` / `id_produto` não existe |
| `PEDIDO_NAO_ENCONTRADO` | 404 | `id_pedido` não existe |
| `ESTOQUE_INSUFICIENTE` | 400 | Quantidade pedida maior que o estoque |
| `ESTOQUE_NEGATIVO` | 400 | Ajuste deixaria o estoque abaixo de zero |
| `REQUISICAO_INVALIDA` | 400 | Payload malformado, campo faltando ou valor fora do contrato |
| `ROTA_NAO_ENCONTRADA` | 404 | URL inexistente |
| `METODO_NAO_PERMITIDO` | 405 | Verbo HTTP não suportado na rota |
| `NAO_AUTENTICADO` | 401 | Cabeçalho `X-API-Key` ausente ou inválido (Marco 2) |
| `ACESSO_NEGADO` | 403 | Chave válida sem permissão para a operação (Marco 2) |
| `ERRO_INTERNO` | 500 | Falha inesperada (sem expor stack trace) |

## Regras de negócio e decisões de projeto

- **Status inicial do pedido:** `PENDENTE_PAGAMENTO`. Máquina de estados: PENDENTE_PAGAMENTO ➔ PAGO ➔ ENVIADO (ou CANCELADO).
- **Fechamento atômico:** a API primeiro valida *todos* os itens (existência e estoque). Só se todos forem válidos ela decrementa o estoque e cria o pedido. Se um item falhar, nenhum estoque é alterado.
- **Ordem de validação:** produto inexistente (404) é verificado antes de estoque insuficiente (400).
- **Itens repetidos:** o mesmo `produto_id` informado mais de uma vez tem as quantidades somadas.
- **Filtro de categoria:** não diferencia maiúsculas e minúsculas. Categoria sem produtos retorna `[]` com 200 OK.
- **Ajuste de estoque:** valor positivo é entrada, negativo é baixa manual e zero é aceito sem alterar o estoque. Se o resultado ficar negativo, a API responde 400.
- **Validação de payload:** o 422 padrão do FastAPI é convertido em **400 Bad Request** no formato padronizado.

## Catálogo inicial

| ID | Produto | Categoria | Preço | Estoque |
|---|---|---|---|---|
| PROD-101 | Mouse Sem Fio | PERIFERICOS | 89,90 | 15 |
| PROD-102 | Teclado Mecânico ABNT2 | PERIFERICOS | 249,90 | 8 |
| PROD-103 | Headset Gamer USB | PERIFERICOS | 199,00 | 5 |
| PROD-201 | Smartphone Android 128GB | ELETRONICOS | 1.499,00 | 10 |
| PROD-202 | Fone Bluetooth TWS | ELETRONICOS | 159,90 | 20 |
| PROD-203 | Smartwatch Fitness | ELETRONICOS | 349,90 | 0 |
| PROD-301 | Monitor LED 24 Full HD | INFORMATICA | 799,00 | 6 |
| PROD-302 | SSD NVMe 1TB | INFORMATICA | 459,90 | 12 |

## Segurança e nuvem (Marco 2)

### Autenticação por API Key (stateless)

As rotas que alteram estado ou consultam um recurso por ID exigem o cabeçalho `X-API-Key`. Cada requisição traz a própria chave; o servidor não guarda sessão.

| Rota | Pública? | Lojista | Cliente |
|---|---|---|---|
| `GET /api/v1/health` | Sim | — | — |
| `GET /api/v1/produtos` | Sim (catálogo é leitura pública) | — | — |
| `POST /api/v1/pedidos` | Não | Qualquer `cliente_id` | Só o próprio `cliente_id` (senão **403**) |
| `GET /api/v1/pedidos/{id}` | Não | Qualquer pedido | Só os próprios (pedido alheio = **404**) |
| `PATCH /api/v1/produtos/{id}/estoque` | Não | Sim | Não (**403**) |

- Sem chave ou chave inválida: **401** `NAO_AUTENTICADO`, com cabeçalho `WWW-Authenticate: ApiKey`.
- Chave válida sem permissão: **403** `ACESSO_NEGADO`.
- No Swagger (`/docs`), use o botão **Authorize** para informar a chave.

### Mitigação de BOLA (OWASP API1)

Ter uma chave válida não basta: o `services.py` confere se o pedido pertence ao cliente da chave. Um cliente que tenta abrir o pedido de outro recebe **404**, a mesma resposta de um pedido inexistente. Assim ninguém descobre quais IDs existem testando `PED-2026-001`, `PED-2026-002`... (IDs sequenciais são fáceis de adivinhar).

### CORS

Configurado com o `CORSMiddleware` do FastAPI: responde ao preflight `OPTIONS` com `Access-Control-Allow-Origin`, `-Methods` (GET, POST, PATCH, OPTIONS) e `-Headers` (Content-Type, Authorization, X-API-Key), com cache de 1 hora. As origens vêm da variável `CORS_ORIGINS` (padrão `*`).

### Variáveis de ambiente

Nenhum segredo está no código. Os valores reais ficam no painel **Environment** do Render (modelo em `.env.example`):

| Variável | Para quê | Exemplo de formato |
|---|---|---|
| `API_KEY_SECRETA` | Chave do lojista (acesso total) | texto longo e aleatório |
| `API_KEYS_CLIENTES` | Chaves dos clientes | `CLI-0042:chave1,CLI-0099:chave2` |
| `CORS_ORIGINS` | Origens liberadas no CORS (opcional) | `*` ou `https://minhaloja.com` |

### Docker

```bash
docker build -t marketpulse-api:v2 .
docker run -d -p 8000:8000 --name api-teste \
  -e API_KEY_SECRETA="teste_local_123" \
  -e API_KEYS_CLIENTES="CLI-0042:cli42,CLI-0099:cli99" \
  marketpulse-api:v2
curl -i http://localhost:8000/api/v1/health
```

- **Multi-stage** sobre `python:3.11-alpine`: o estágio final só tem o Python, as dependências e a pasta `app/`.
- Roda como usuário sem privilégios, com **Uvicorn** (servidor ASGI de produção) na porta `$PORT` que o Render injeta.
- **1 worker**, de propósito: os dados ficam em memória, e vários processos teriam estoques diferentes entre si.
- O `.dockerignore` deixa de fora `venv/`, caches, `.env`, `.git/`, testes e a coleção do Postman.

### Deploy no Render

Web Service com **Runtime: Docker**, plano Free, ligado à branch `main` (deploy automático a cada push). Healthcheck em `/api/v1/health`. O HTTPS (TLS) é fornecido pelo proxy reverso do Render.

> No plano Free o serviço "dorme" após ~15 minutos sem acesso; a primeira requisição depois disso pode levar cerca de 1 minuto. Ao acordar, os dados em memória voltam ao catálogo inicial.

## Testes

### Postman

1. Suba a API localmente ou use a URL do Render.
2. No Postman: **Import** → `MarketPulse-API-Collection.postman_collection.json`.
3. Na aba **Variables** da coleção, ajuste `baseUrl` e preencha `apiKey` (lojista), `apiKeyCliente42` e `apiKeyCliente99` com as chaves configuradas. **Não salve as chaves reais no repositório.**
4. Rode a coleção pelo **Collection Runner**, na ordem, com a API recém-iniciada.

A coleção tem 23 requisições (46 verificações): sucesso e erro dos 4 endpoints, mais a pasta **5. Segurança** com healthcheck, 401, preflight CORS e os testes de BOLA (403/404).

### Testes automatizados (pytest)

```bash
pip install pytest httpx2
pytest -v
```

São 75 testes: 40 de ponta a ponta, 11 das regras de negócio e 24 de segurança (Marco 2). Os testes definem as próprias chaves; não é preciso configurar nada.
