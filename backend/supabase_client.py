import os
from pathlib import Path

from supabase import create_client, Client, ClientOptions


def carregar_configuracoes():
    """Lê .env local quando existir e prioriza variáveis de ambiente (Codespaces)."""
    arquivo = Path(__file__).resolve().parent.parent / ".env"
    configuracoes = {}

    if arquivo.is_file():
        for linha in arquivo.read_text(encoding="utf-8-sig").splitlines():
            linha = linha.strip()
            if not linha or linha.startswith("#") or "=" not in linha:
                continue
            chave, valor = linha.split("=", 1)
            configuracoes[chave.strip()] = valor.strip().strip('"').strip("'")

    for chave in ("SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY"):
        if os.environ.get(chave):
            configuracoes[chave] = os.environ[chave]

    return configuracoes


def criar_cliente_supabase() -> Client:
    """Cria um cliente Supabase com chave publicável, sem compartilhar autenticação."""
    config = carregar_configuracoes()
    url = config.get("SUPABASE_URL")
    chave = config.get("SUPABASE_PUBLISHABLE_KEY")
    if not url or not chave:
        raise RuntimeError("Configuração Supabase incompleta.")

    return create_client(url, chave, options=ClientOptions(auto_refresh_token=False))
