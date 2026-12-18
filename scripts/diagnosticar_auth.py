"""Consulta somente leitura da disponibilidade do Supabase Auth, sem dados pessoais."""

import sys
import socket
from urllib.parse import urlsplit

import httpx

from backend.supabase_client import carregar_configuracoes


def main():
    config = carregar_configuracoes()
    url = config.get("SUPABASE_URL", "").rstrip("/")
    chave = config.get("SUPABASE_PUBLISHABLE_KEY", "")
    if not url.startswith("https://") or not chave:
        print("Configuração local incompleta.")
        return 2
    try:
        with httpx.Client(timeout=8, follow_redirects=False, trust_env=False) as cliente:
            resposta = cliente.get(url + "/auth/v1/settings", headers={"apikey": chave})
        print(f"Auth settings: HTTP {resposta.status_code}")
        if resposta.status_code != 200:
            return 2
        dados = resposta.json()
        email = dados.get("external", {}).get("email")
        print("Provedor de e-mail:", "habilitado" if email is True else
              "desabilitado" if email is False else "não informado")
        return 0
    except (httpx.HTTPError, ValueError) as erro:
        print("Auth settings: indisponível (" + type(erro).__name__ + ").")
        for rotulo, host in (("DNS geral", "supabase.com"),
                             ("DNS projeto", urlsplit(url).hostname)):
            try:
                socket.getaddrinfo(host, 443)
                print(rotulo + ": disponível")
            except OSError:
                print(rotulo + ": indisponível")
        if urlsplit(url).hostname:
            try:
                with httpx.Client(timeout=5, follow_redirects=False) as cliente:
                    dns = cliente.get("https://cloudflare-dns.com/dns-query",
                        params={"name": urlsplit(url).hostname, "type": "A"},
                        headers={"accept": "application/dns-json"})
                if dns.status_code == 200:
                    codigo = dns.json().get("Status")
                    print("DNS público do projeto:", "encontrado" if codigo == 0 else
                          "não encontrado" if codigo == 3 else "resposta inconclusiva")
            except (httpx.HTTPError, ValueError):
                print("DNS público do projeto: consulta indisponível")
        return 2


if __name__ == "__main__":
    sys.exit(main())
