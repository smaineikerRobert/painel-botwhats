"""Inventário somente leitura da API PostgREST; nunca imprime URL ou chave."""

import json
import sys

import httpx

from backend.supabase_client import carregar_configuracoes


def main():
    config = carregar_configuracoes()
    url = config.get("SUPABASE_URL", "").rstrip("/")
    chave = config.get("SUPABASE_PUBLISHABLE_KEY", "")
    if not url.startswith("https://") or not chave:
        print("Configuração de leitura indisponível.")
        return 2
    try:
        with httpx.Client(timeout=8, follow_redirects=False, trust_env=False) as cliente:
            resposta = cliente.get(url + "/rest/v1/", headers={
                "apikey": chave, "Accept": "application/openapi+json"})
        if resposta.status_code != 200:
            print(f"Inventário indisponível: HTTP {resposta.status_code}.")
            return 2
        esquema = resposta.json()
        caminhos = esquema.get("paths", {})
        print(json.dumps({
            "tabelas_expostas": sorted(c[1:] for c in caminhos if c.startswith("/") and not c.startswith("/rpc/") and c != "/"),
            "rpcs_expostas": sorted(c.removeprefix("/rpc/") for c in caminhos if c.startswith("/rpc/")),
            "observacao": "OpenAPI mostra somente objetos expostos ao papel da chave; não revela definições SQL, grants ou RLS."
        }, ensure_ascii=False, indent=2))
        return 0
    except (httpx.HTTPError, ValueError):
        print("Inventário indisponível por rede ou resposta inválida.")
        return 2


if __name__ == "__main__":
    sys.exit(main())
