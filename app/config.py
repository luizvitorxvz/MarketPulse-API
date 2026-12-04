"""
Configuração da MarketPulse API lida EXCLUSIVAMENTE de variáveis de ambiente.

Nenhum segredo fica no código-fonte (Requisito 7 do Marco 2). Em produção os
valores são cadastrados no painel "Environment Variables" do Render; em
desenvolvimento, no terminal (ver .env.example e README).

Variáveis:
- API_KEY_SECRETA    chave do LOJISTA (administrador): acesso total.
- API_KEYS_CLIENTES  chaves dos CLIENTES no formato "CLI-0042:chave1,CLI-0099:chave2".
                     Cada chave só enxerga e cria pedidos do próprio cliente (BOLA).
- CORS_ORIGINS       origens liberadas no CORS, separadas por vírgula ("*" = todas).

As funções leem o ambiente a cada chamada, para que os testes possam trocar
os valores sem reiniciar o processo.
"""

import os
from typing import Dict, List


def chave_admin() -> str:
    """Chave do lojista. Vazia = nenhuma chave de administrador configurada."""
    return os.getenv("API_KEY_SECRETA", "").strip()


def chaves_clientes() -> Dict[str, str]:
    """Mapa chave -> cliente_id, a partir de API_KEYS_CLIENTES."""
    mapa: Dict[str, str] = {}
    bruto = os.getenv("API_KEYS_CLIENTES", "")
    for par in bruto.split(","):
        if ":" not in par:
            continue
        cliente_id, chave = (parte.strip() for parte in par.split(":", 1))
        if cliente_id and chave:
            mapa[chave] = cliente_id
    return mapa


def origens_cors() -> List[str]:
    """Origens autorizadas no CORS. Padrão: todas ("*")."""
    origens = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
    return origens or ["*"]
