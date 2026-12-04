"""
Camada Web (Controller) da MarketPulse API.

Responsabilidades:
- expor os 4 endpoints RESTful da ficha do Domínio 3 (Varejo & E-commerce)
  e a rota pública de healthcheck;
- exigir a credencial X-API-Key nas rotas protegidas (Marco 2) e aplicar CORS;
- delegar todo o processamento à camada de serviços (services.py);
- traduzir exceções em Status Codes HTTP semânticos com JSON de erro padronizado;
- publicar a documentação OpenAPI interativa em /docs (Swagger UI).

Execução local:  uvicorn app.main:app --reload
(defina antes API_KEY_SECRETA e API_KEYS_CLIENTES; veja o README)
"""

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import Depends, FastAPI, Query, Request, Security, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.security import APIKeyHeader
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import config, seguranca, services
from app.schemas import (
    AjusteEstoqueDTO,
    AjusteEstoqueResponseDTO,
    CriarPedidoDTO,
    ErroPadronizadoDTO,
    HealthDTO,
    PedidoDTO,
    ProdutoDTO,
)
from app.seguranca import Credencial

VERSAO = "2.0.0"

app = FastAPI(
    title="MarketPulse API — Varejo & E-commerce",
    description=(
        "Web Service RESTful da rede **MarketPulse Varejo** para consulta de catálogo, "
        "fechamento de pedidos de compra e ajuste de estoque.\n\n"
        "**Máquina de estados do pedido:** PENDENTE_PAGAMENTO ➔ PAGO ➔ ENVIADO (ou CANCELADO).\n\n"
        "Todos os erros seguem o formato padronizado "
        "`{codigo_erro, mensagem, timestamp}`.\n\n"
        "**Autenticação (Marco 2):** as rotas com cadeado exigem o cabeçalho "
        "`X-API-Key`. Use o botão **Authorize** para informar a chave. "
        "Chave ausente ou inválida = **401**; chave válida sem permissão = **403**. "
        "Um cliente só enxerga os próprios pedidos (mitigação de BOLA)."
    ),
    version=VERSAO,
    openapi_tags=[
        {"name": "Produtos", "description": "Catálogo e controle de estoque"},
        {"name": "Pedidos", "description": "Fechamento e consulta de pedidos"},
        {"name": "Infraestrutura", "description": "Verificação de saúde do serviço"},
    ],
)

# ---------------------------------------------------------------------------
# CORS (Requisito 2): responde ao preflight OPTIONS antes de qualquer rota.
# allow_credentials=False porque a autenticação é por cabeçalho (X-API-Key),
# não por cookies; isso também mantém válido o uso de "*" nas origens.
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.origens_cors(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-API-Key"],
    max_age=3600,
)


# ---------------------------------------------------------------------------
# Tratamento de exceções -> JSON de erro padronizado
# ---------------------------------------------------------------------------

def _agora_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resposta_erro(status_code: int, codigo_erro: str, mensagem: str) -> JSONResponse:
    corpo = ErroPadronizadoDTO(
        codigo_erro=codigo_erro, mensagem=mensagem, timestamp=_agora_iso()
    )
    return JSONResponse(status_code=status_code, content=corpo.model_dump())


@app.exception_handler(services.RecursoNaoEncontrado)
async def tratar_nao_encontrado(_: Request, exc: services.RecursoNaoEncontrado):
    return _resposta_erro(status.HTTP_404_NOT_FOUND, exc.codigo_erro, exc.mensagem)


@app.exception_handler(services.RegraNegocioViolada)
async def tratar_regra_violada(_: Request, exc: services.RegraNegocioViolada):
    return _resposta_erro(status.HTTP_400_BAD_REQUEST, exc.codigo_erro, exc.mensagem)


@app.exception_handler(services.NaoAutenticado)
async def tratar_nao_autenticado(_: Request, exc: services.NaoAutenticado):
    resposta = _resposta_erro(status.HTTP_401_UNAUTHORIZED, exc.codigo_erro, exc.mensagem)
    resposta.headers["WWW-Authenticate"] = "ApiKey"
    return resposta


@app.exception_handler(services.AcessoNegado)
async def tratar_acesso_negado(_: Request, exc: services.AcessoNegado):
    return _resposta_erro(status.HTTP_403_FORBIDDEN, exc.codigo_erro, exc.mensagem)


@app.exception_handler(RequestValidationError)
async def tratar_validacao(_: Request, exc: RequestValidationError):
    """Converte o 422 padrão do FastAPI/Pydantic em 400 Bad Request padronizado."""
    detalhes = []
    for erro in exc.errors():
        if erro.get("type") == "json_invalid":
            detalhes.append("corpo da requisição não é um JSON válido")
            continue
        campo = ".".join(str(p) for p in erro.get("loc", []) if p != "body")
        detalhes.append(f"{campo or 'corpo'}: {erro.get('msg')}")
    mensagem = "Requisição inválida. " + "; ".join(detalhes)
    return _resposta_erro(status.HTTP_400_BAD_REQUEST, "REQUISICAO_INVALIDA", mensagem)


@app.exception_handler(StarletteHTTPException)
async def tratar_http(_: Request, exc: StarletteHTTPException):
    """Rotas inexistentes (404), verbo não permitido (405) etc. também no formato padrão."""
    codigos = {404: "ROTA_NAO_ENCONTRADA", 405: "METODO_NAO_PERMITIDO"}
    return _resposta_erro(
        exc.status_code, codigos.get(exc.status_code, "ERRO_HTTP"), str(exc.detail)
    )


@app.exception_handler(Exception)
async def tratar_erro_inesperado(_: Request, __: Exception):
    """Nunca expõe stack trace ao cliente."""
    return _resposta_erro(
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        "ERRO_INTERNO",
        "Ocorreu um erro inesperado ao processar a requisição.",
    )


ERRO_400 = {"model": ErroPadronizadoDTO, "description": "Requisição inválida ou regra de negócio violada"}
ERRO_401 = {"model": ErroPadronizadoDTO, "description": "Cabeçalho X-API-Key ausente ou inválido"}
ERRO_403 = {"model": ErroPadronizadoDTO, "description": "Credencial válida, mas sem permissão"}
ERRO_404 = {"model": ErroPadronizadoDTO, "description": "Recurso não encontrado"}


# ---------------------------------------------------------------------------
# Autenticação stateless (Requisito 1): cada requisição traz a própria chave.
# ---------------------------------------------------------------------------

_esquema_api_key = APIKeyHeader(
    name="X-API-Key",
    auto_error=False,
    description="Chave de acesso. Lojista: acesso total. Cliente: só os próprios pedidos.",
)


def exigir_credencial(chave: Optional[str] = Security(_esquema_api_key)) -> Credencial:
    """Bloqueia a requisição com 401 antes de chegar à regra de negócio."""
    credencial = seguranca.identificar(chave)
    if credencial is None:
        raise services.NaoAutenticado()
    return credencial


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/", include_in_schema=False)
def raiz():
    return RedirectResponse(url="/docs")


@app.get(
    "/api/v1/health",
    response_model=HealthDTO,
    status_code=status.HTTP_200_OK,
    summary="Healthcheck (rota pública)",
    tags=["Infraestrutura"],
)
def healthcheck():
    """Indica que o serviço está no ar. Não exige autenticação."""
    return HealthDTO(status="ONLINE", servico="MarketPulse API", versao=VERSAO)


@app.get(
    "/api/v1/produtos",
    response_model=List[ProdutoDTO],
    status_code=status.HTTP_200_OK,
    responses={400: ERRO_400},
    summary="Consultar catálogo de produtos",
    tags=["Produtos"],
)
def consultar_catalogo(
    categoria: Optional[str] = Query(
        None,
        description="Filtra por categoria (ex: PERIFERICOS, ELETRONICOS, INFORMATICA). "
        "Não diferencia maiúsculas/minúsculas.",
        examples=["PERIFERICOS"],
    ),
):
    """
    Retorna o catálogo de produtos com preço e quantidade em estoque.

    - Sem filtro: todos os produtos.
    - Categoria sem produtos: lista vazia `[]` (200 OK).
    """
    return services.listar_catalogo(categoria)


@app.post(
    "/api/v1/pedidos",
    response_model=PedidoDTO,
    status_code=status.HTTP_201_CREATED,
    responses={400: ERRO_400, 401: ERRO_401, 403: ERRO_403, 404: ERRO_404},
    summary="Processar e fechar pedido",
    tags=["Pedidos"],
)
def fechar_pedido(payload: CriarPedidoDTO, credencial: Credencial = Depends(exigir_credencial)):
    """
    Fecha um pedido de compra.

    1. Verifica se todos os produtos existem (**404** se algum não existir).
    2. Verifica se há estoque suficiente para cada item (**400** se faltar).
    3. Se tudo estiver válido, decrementa o estoque e cria o pedido com status
       `PENDENTE_PAGAMENTO` (**201**).

    A operação é atômica: se qualquer item falhar, nenhum estoque é alterado.

    **Segurança:** exige `X-API-Key` (**401** sem ela). Um cliente só pode fechar
    pedidos com o próprio `cliente_id` (**403** caso contrário).
    """
    return services.fechar_pedido(payload, credencial)


@app.get(
    "/api/v1/pedidos/{id_pedido}",
    response_model=PedidoDTO,
    status_code=status.HTTP_200_OK,
    responses={401: ERRO_401, 404: ERRO_404},
    summary="Detalhar resumo do pedido",
    tags=["Pedidos"],
)
def detalhar_pedido(id_pedido: str, credencial: Credencial = Depends(exigir_credencial)):
    """
    Retorna o resumo completo de um pedido pelo seu ID (ex: `PED-2026-001`).

    **Segurança (BOLA):** exige `X-API-Key`. Um cliente só vê os próprios pedidos;
    o pedido de outro cliente responde **404**, igual a um pedido inexistente.
    """
    return services.obter_pedido(id_pedido, credencial)


@app.patch(
    "/api/v1/produtos/{id_produto}/estoque",
    response_model=AjusteEstoqueResponseDTO,
    status_code=status.HTTP_200_OK,
    responses={400: ERRO_400, 401: ERRO_401, 403: ERRO_403, 404: ERRO_404},
    summary="Reposição/ajuste de estoque",
    tags=["Produtos"],
)
def ajustar_estoque(
    id_produto: str, payload: AjusteEstoqueDTO, credencial: Credencial = Depends(exigir_credencial)
):
    """
    Ajusta o estoque de um produto.

    - `quantidade_adicional` positiva: entrada/reposição.
    - `quantidade_adicional` negativa: baixa manual.
    - **400** se o ajuste resultar em estoque negativo; **404** se o produto não existir.
    - **Segurança:** exige `X-API-Key` do **lojista** (**401** sem chave; **403** com chave de cliente).
    """
    return services.ajustar_estoque(id_produto, payload, credencial)
