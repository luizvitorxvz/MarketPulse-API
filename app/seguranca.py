"""
Identificação de quem chama a API a partir do cabeçalho X-API-Key.

Este módulo NÃO conhece HTTP: recebe a chave como texto e devolve uma
Credencial (ou None). Quem lê o cabeçalho e responde 401 é o main.py; quem
decide o que cada credencial pode fazer (autorização por objeto / BOLA) é o
services.py.

Perfis:
- LOJISTA (chave API_KEY_SECRETA): acesso total, inclusive ajuste de estoque
  e consulta de qualquer pedido.
- CLIENTE (chave de API_KEYS_CLIENTES): cria e consulta SOMENTE os próprios
  pedidos; não ajusta estoque.
"""

import hmac
from dataclasses import dataclass
from typing import Optional

from app import config


@dataclass(frozen=True)
class Credencial:
    """Quem está fazendo a requisição. Imutável e válida só para aquela requisição."""

    perfil: str                       # "LOJISTA" ou "CLIENTE"
    cliente_id: Optional[str] = None  # preenchido apenas para o perfil CLIENTE

    @property
    def is_lojista(self) -> bool:
        return self.perfil == "LOJISTA"


def _mesma_chave(recebida: str, esperada: str) -> bool:
    """Comparação em tempo constante (evita ataques de timing na chave)."""
    return hmac.compare_digest(recebida.encode("utf-8"), esperada.encode("utf-8"))


def identificar(chave: Optional[str]) -> Optional[Credencial]:
    """Converte a chave recebida em Credencial. Chave ausente ou desconhecida = None."""
    if not chave:
        return None

    admin = config.chave_admin()
    if admin and _mesma_chave(chave, admin):
        return Credencial(perfil="LOJISTA")

    for chave_cliente, cliente_id in config.chaves_clientes().items():
        if _mesma_chave(chave, chave_cliente):
            return Credencial(perfil="CLIENTE", cliente_id=cliente_id)

    return None
